"""
Local FFmpeg Video & Subtitle Render Engine.
Spec Reference: Section 2.4 (Export Flow), Section 5.1/5.2 (Codecs & Containers).
Supports:
1. MP4 with burned-in captions, aspect ratio framing (fit/fill/blur), kinetic animations.
2. Transparent MOV overlay (PNG rgba) for NLEs (Premiere/Resolve/FCP).
3. Sub-clip range export (range_from, range_to).
4. Frame-accurate raw RGBA streaming pipe to FFmpeg — zero ffconcat drift and full
   preview-to-export kinetic animation parity across fast and slow speech.
"""

import math
import os
import re
import subprocess
import tempfile
from typing import Dict, List, Any, Optional, Tuple, Callable, Set
from src.export.motion import draw_motion, word_motion
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from src.asr.audio_utils import get_media_metadata
from src.export.pairs import draw_pair
from src.export.sound import make_stem, mix_filter
from src.export.subtitle_writer import filter_blocks_by_range

_FONT_CACHE: Dict[tuple, ImageFont.FreeTypeFont] = {}

NON_ESSENTIAL_WORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "did", "do", "does",
    "for", "from", "had", "has", "have", "he", "her", "his", "i", "if", "in", "into", "is",
    "it", "its", "my", "no", "not", "of", "on", "or", "our", "out", "she", "so", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "those", "to", "us",
    "very", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will",
    "with", "you", "your",
    "ab", "aaj", "agar", "aise", "apna", "apne", "apni", "aur", "bahut", "bhi", "bilkul",
    "ek", "hai", "hain", "hi", "ho", "hoon", "hum", "humne", "jab", "jaise", "ka", "kab",
    "kaha", "kaise", "kal", "kar", "kare", "karna", "karo", "ke", "ki", "kiya", "kisi",
    "ko", "koi", "kuch", "kya", "kyun", "kyunki", "lekin", "main", "maine", "matlab",
    "me", "mein", "mera", "mere", "meri", "na", "nahi", "par", "pe", "phir", "raha",
    "rahe", "rahi", "se", "tab", "tha", "thi", "toh", "tum", "uska", "uske", "uski",
    "usne", "waise", "wo", "ya", "yaar", "ye",
}


def select_essential_word_indices(words: List[Dict[str, Any]]) -> Set[int]:
    """Selects only high-salience/essential words for Times New Roman MT italic pairing."""
    essential: Set[int] = set()
    if any(w.get("is_highlight") is True for w in words):
        for idx, w in enumerate(words):
            if w.get("is_highlight") is True:
                essential.add(idx)
        return essential

    candidates = []
    for idx, w in enumerate(words):
        if w.get("is_highlight") is False:
            continue
        raw = str(w.get("text", "")).strip()
        alnum = re.sub(r"[^\w]", "", raw)
        core = alnum.lower()
        if not core or core in NON_ESSENTIAL_WORDS:
            continue
        is_acronym = len(alnum) >= 2 and alnum.isupper()
        has_digit = any(c.isdigit() for c in core)
        if len(core) < 4 and not is_acronym and not has_digit:
            continue
        score = len(core)
        if is_acronym or has_digit:
            score += 4
        if idx > 0 and raw and raw[0].isupper():
            score += 2
        candidates.append((score, idx))

    candidates.sort(key=lambda pair: (-pair[0], pair[1]))
    limit = max(1, min(2, (len(words) // 2) or 1))
    for _, idx in candidates[:limit]:
        essential.add(idx)
    return essential


def get_font(family: str, size: int, italic: bool = False) -> Any:
    key = (family, size, italic)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    custom_dir = os.path.join(base_dir, "data", "custom_fonts")
    clean_fam = family.replace(" ", "")

    candidates = []
    if family in ("Times New Roman MT", "Times New Roman", "Tinos"):
        if italic:
            candidates.extend([
                os.path.join(custom_dir, "Tinos-BoldItalic.ttf"),
                os.path.join(custom_dir, "TimesNewRomanMT-Italic.ttf"),
                "/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf",
                "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf",
            ])
        else:
            candidates.extend([
                os.path.join(custom_dir, "TimesNewRomanMT.ttf"),
                "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
                "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
            ])
    elif family == "Inter":
        candidates.extend([
            os.path.join(custom_dir, "Inter-Bold.ttf"),
            os.path.join(custom_dir, "Inter-SemiBold.ttf"),
        ])

    candidates.extend([
        os.path.join(custom_dir, f"{clean_fam}.ttf"),
        os.path.join(custom_dir, f"{clean_fam}-Regular.ttf"),
        os.path.join(custom_dir, f"{clean_fam}-Bold.ttf"),
        os.path.join(custom_dir, f"{clean_fam}[wght].ttf"),
        os.path.join(custom_dir, "Inter-Bold.ttf"),
        os.path.join(custom_dir, "Baloo2.ttf"),
        os.path.join(custom_dir, "Anton.ttf"),
        os.path.join(custom_dir, "Montserrat.ttf"),
        os.path.join(custom_dir, "Teko.ttf"),
        os.path.join(custom_dir, "Kalam.ttf"),
        os.path.join(custom_dir, "PlayfairDisplay.ttf"),
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
        "/System/Library/Fonts/Supplemental/Impact.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNS.ttf",
    ])
    font = None
    for c in candidates:
        if os.path.exists(c):
            try:
                font = ImageFont.truetype(c, size)
                break
            except Exception:
                continue

    if font is None:
        font = ImageFont.load_default()

    _FONT_CACHE[key] = font
    return font


def _ease_out_back(t: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def compute_word_animation_state(
    anim_type: str,
    elapsed: float,
    word_dur: float,
    height: int,
) -> Tuple[float, int, float, float]:
    """
    Computes adaptive kinetic motion state (scale, offset_y_px, alpha, glow_bonus)
    for both fast bursts and slow drawn-out words.
    Separates attack duration (capped at 160ms) from word hold duration so slow
    words stay snappy and rapid flurries never bleed into subsequent words.
    """
    eff_dur = max(0.06, word_dur)
    attack_dur = min(0.16, max(0.055, eff_dur * 0.65))
    attack_prog = min(1.0, max(0.0, elapsed / attack_dur))
    hold_prog = min(1.0, max(0.0, elapsed / eff_dur))

    scale = 1.0
    offset_y = 0.0
    alpha = 1.0
    glow_bonus = 0.0
    y_unit = height / 1080.0

    if anim_type == "word_slide_in":
        slide_dur = min(0.28, max(0.055, eff_dur * 0.85))
        slide_prog = min(1.0, max(0.0, elapsed / slide_dur))
        ease_out = 1.0 - (1.0 - slide_prog) ** 3
        offset_y = 20.0 * (1.0 - ease_out) * y_unit
        alpha = min(1.0, ease_out * 1.15)
        scale = 0.94 + 0.06 * ease_out
    elif anim_type in ("marker", "none", "karaoke"):
        remaining = (1-attack_prog)**2
        scale = 1-.16*remaining
        offset_y = 14*remaining*y_unit
        alpha = 1-.55*remaining
    elif anim_type in ("pop", "bounce"):
        if attack_prog < 1.0:
            scale = 1.0 + 0.16 * math.sin(attack_prog * math.pi)
        elif anim_type == "bounce":
            scale = 1.04
    elif anim_type == "hormozi":
        ease = 1.0 - (1.0 - attack_prog) ** 2
        scale = 1.0 + 0.14 * ease
        offset_y = -6.0 * y_unit * ease
    elif anim_type in ("glow_pulse", "neon_glow"):
        glow_bonus = 14.0 * y_unit * math.sin(hold_prog * math.pi)
        scale = 1.0 + 0.05 * math.sin(attack_prog * math.pi)
    elif anim_type == "slide_up":
        ease = 1.0 - (1.0 - attack_prog) ** 2
        offset_y = (10.0 * (1.0 - ease) - 4.0 * ease) * y_unit
    elif anim_type in ("zoom_in", "solo"):
        scale = 0.90 + 0.14 * _ease_out_back(attack_prog)
    elif anim_type == "fade":
        alpha = min(1.0, 0.35 + 0.65 * attack_prog)

    return round(scale, 3), int(round(offset_y)), round(alpha, 3), round(glow_bonus, 2)


def _hex_to_rgba(hex_color: str, alpha_override: Optional[float] = None) -> Tuple[int, int, int, int]:
    c = hex_color.strip().lstrip("#")
    if len(c) == 6:
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        a = 255
    elif len(c) == 8:
        r, g, b, a = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), int(c[6:8], 16)
    else:
        return (255, 255, 255, 255)
    if alpha_override is not None:
        a = max(0, min(255, int(round(a * alpha_override))))
    return (r, g, b, a)


def render_caption_image(
    block: Optional[Dict[str, Any]],
    active_idx: Optional[int],
    style: Dict[str, Any],
    width: int,
    height: int,
    progress_ratio: Optional[float] = None,
    anim_state: Optional[Tuple[float, int, float, float]] = None,
    word_states: Optional[Dict[int, Tuple[float, int, float, float]]] = None,
    frame_time: Optional[float] = None,
) -> Image.Image:
    """
    Renders a single transparent RGBA caption frame with base-layout stability,
    supporting Inter + Times New Roman MT pairing and word-synced slide-in animations.
    """
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)

    if block is not None and style.get("keyword_scale"):
        draw_pair(im, block, style, block["end"] if frame_time is None else frame_time)
    elif block is not None:
        font_fam = style.get("font_family", "Baloo 2")
        is_pairing = (font_fam == "Inter + Times New Roman MT")
        font_size_scale = float(style.get("font_size", 100)) / 100.0
        font_size = int(round(52.0 * (height / 1080.0) * font_size_scale))
        font_size = max(24, min(160, font_size))

        def pick_font(use_serif_italic: bool, scale: float = 1.0) -> Any:
            target_px = max(12, int(round(font_size * scale * (1.07 if (is_pairing and use_serif_italic) else 1.0))))
            if is_pairing:
                if use_serif_italic:
                    return get_font("Times New Roman MT", target_px, italic=True)
                return get_font("Inter", target_px, italic=False)
            return get_font(font_fam, target_px, italic=style.get("italic", False))

        base_font = pick_font(False)
        words = [w for w in block.get("words", []) if w.get("type", "word") == "word"]
        text_case = style.get("text_case", "default")

        def transform_case(txt: str) -> str:
            if text_case == "upper":
                return txt.upper()
            if text_case == "lower":
                return txt.lower()
            return txt

        raw_word_objs = words if words else [{"text": t} for t in block.get("text", "").split()]
        display_words = [transform_case(w["text"]) for w in raw_word_objs]
        essential_indices = select_essential_word_indices(raw_word_objs) if is_pairing else set()
        disable_highlight = bool(style.get("disable_highlight", False))

        mode = style.get("animation")
        custom = word_motion(style, font_fam)
        if custom and frame_time is None:
            frame_time = block["end"]
        longest = max((base_font.getlength(t) for t in display_words), default=0)
        if longest > width * .84:
            font_size = max(1, int(font_size * width * .84 / longest))
            base_font = pick_font(False)
        if mode == "solo" and active_idx is not None:
            display_words = [display_words[active_idx]]
            raw_word_objs = [raw_word_objs[active_idx]]
            active_idx = 0
        space_w = round(max(base_font.getlength(" "), font_size * (.36 if mode == "marker" else .22)))

        scale_val, offset_y, alpha_val, glow_bonus = anim_state or (1.08 if active_idx is not None else 1.0, 0, 1.0, 0.0)

        # Pre-measure all words at base size so progressive slide-in / active scaling never shifts neighbors
        word_metrics = []
        for idx, dw in enumerate(display_words):
            is_hl = bool(raw_word_objs[idx].get("is_highlight", False))
            is_essential = is_pairing and (idx in essential_indices)
            wf = pick_font(is_essential)
            ww = round(wf.getlength(dw))
            word_metrics.append({
                "displayText": dw,
                "width": ww,
                "is_highlight": is_hl,
                "is_essential": is_essential,
            })

        max_line_w = width * 0.84
        lines = []
        curr_line = []
        curr_line_w = 0

        for idx, m in enumerate(word_metrics):
            add_w = m["width"] + (space_w if curr_line else 0)
            if curr_line and (curr_line_w + add_w > max_line_w):
                lines.append({"words": curr_line, "width": curr_line_w})
                curr_line = [(idx, m)]
                curr_line_w = m["width"]
            else:
                curr_line.append((idx, m))
                curr_line_w += add_w

        if curr_line:
            lines.append({"words": curr_line, "width": curr_line_w})

        line_h = int(round(font_size * 1.25))
        pos_y_pct = float(style.get("position_y", 80))
        pos_y = int(round(height * (pos_y_pct / 100.0)))
        start_y = pos_y - int(round(((len(lines) - 1) * line_h) / 2))

        outline_color = style.get("outline_color", "#000000")
        outline_w = int(round(float(style.get("outline_width", 2.0)) * 3 * (height / 1080.0)))
        shadow_pct = float(style.get("shadow_percent", 30))

        # Optional background box
        if style.get("box_enabled", False):
            box_pad = int(round(16 * (height / 1080.0)))
            box_color = style.get("box_color", "#000000B3")
            for l_idx, line in enumerate(lines):
                if word_states is not None and line["words"][0][0] not in word_states:
                    continue
                ly = start_y + l_idx * line_h
                lx = (width - line["width"]) // 2
                draw.rounded_rectangle(
                    (lx - box_pad, ly - font_size - box_pad // 2, lx + line["width"] + box_pad, ly + box_pad),
                    radius=8,
                    fill=box_color,
                )

        # Draw non-active words first (skipping unrevealed words in word_slide_in mode)
        active_draw_info = None
        for l_idx, line in enumerate(lines):
            line_y = start_y + l_idx * line_h
            cur_x = (width - line["width"]) // 2

            for orig_idx, m in line["words"]:
                if word_states is not None and orig_idx not in word_states:
                    cur_x += m["width"] + space_w
                    continue

                is_active = (active_idx is not None and orig_idx == active_idx)
                if custom:
                    current = is_active and not disable_highlight
                    past = mode == "karaoke" and active_idx is not None and orig_idx < active_idx
                    use_accent = custom != "karaoke" and (current or past)
                    draw_motion(im, custom, raw_word_objs[orig_idx], frame_time, m["displayText"],
                                cur_x + m["width"]/2, line_y, base_font,
                                style["active_color" if use_accent else "text_color"], style,
                                outline=outline_w*2,
                                box=current and mode == "marker" and custom != "highlight",
                                glow=.34 if current and mode == "glow_pulse" else 0)
                    cur_x += m["width"] + space_w
                    continue
                if is_active and not disable_highlight:
                    active_draw_info = (cur_x, line_y, m)
                    cur_x += m["width"] + space_w
                    continue

                w_scale, w_off_y, w_alpha, _ = word_states[orig_idx] if (word_states is not None and orig_idx in word_states) else (1.0, 0, 1.0, 0.0)
                wf = pick_font(m["is_essential"], scale=w_scale)
                w_bbox = wf.getbbox(m["displayText"])
                w_w = w_bbox[2] - w_bbox[0]
                w_draw_x = (cur_x + m["width"] // 2) - w_w // 2
                w_draw_y = line_y + w_off_y

                fill_color = style.get("keyword_color", "#FFDF00") if (m["is_highlight"] and not disable_highlight) else style.get("text_color", "#FFFFFF")
                if mode == "karaoke" and active_idx is not None and orig_idx < active_idx:
                    fill_color = style.get("active_color", "#FFDF00")
                if shadow_pct > 0:
                    s_off = max(2, int(round(4 * (height / 1080.0))))
                    draw.text((w_draw_x + s_off, w_draw_y + s_off), m["displayText"], font=wf, fill=_hex_to_rgba("#000000", 0.69 * w_alpha), anchor="ls")

                draw.text(
                    (w_draw_x, w_draw_y),
                    m["displayText"],
                    font=wf,
                    fill=_hex_to_rgba(fill_color, w_alpha),
                    stroke_width=outline_w,
                    stroke_fill=_hex_to_rgba(outline_color, w_alpha),
                    anchor="ls",
                )
                cur_x += m["width"] + space_w

        if active_draw_info is not None:
            cur_x, line_y, m = active_draw_info
            if word_states is not None and active_idx in word_states:
                scale_val, offset_y, alpha_val, glow_bonus = word_states[active_idx]
            active_font = pick_font(m["is_essential"], scale=scale_val)
            active_font_size = max(12, int(round(font_size * scale_val * (1.07 if (is_pairing and m["is_essential"]) else 1.0))))
            a_bbox = active_font.getbbox(m["displayText"])
            a_w = a_bbox[2] - a_bbox[0]
            center_x = cur_x + m["width"] // 2
            draw_x = center_x - a_w // 2
            draw_y = line_y + offset_y

            glow_color = style.get("active_color", "#D4FF3F")
            if mode == "marker":
                pad = round(font_size * .13)
                draw.rounded_rectangle(
                    (cur_x-pad, draw_y-font_size*.94, cur_x+m["width"]+pad, draw_y+font_size*.24),
                    radius=round(font_size*.16), fill=glow_color)
                glow_color = "#FFFFFF"
            if style.get("glow_percent", 0) or mode in ("glow_pulse", "neon_glow"):
                glow_pad = int(round(40 * (height / 1080.0)))
                gw = a_w + glow_pad * 2
                gh = int(round(active_font_size * 1.8)) + glow_pad * 2
                glow_img = Image.new("RGBA", (max(1, gw), max(1, gh)), (0, 0, 0, 0))
                g_draw = ImageDraw.Draw(glow_img)
                g_stroke = outline_w + int(round((12 * (height / 1080.0)) + glow_bonus))
                g_draw.text(
                    (glow_pad, glow_pad + int(round(active_font_size * 1.35))),
                    m["displayText"],
                    font=active_font,
                    fill=_hex_to_rgba(glow_color, alpha_val),
                    stroke_width=g_stroke,
                    stroke_fill=_hex_to_rgba(glow_color, alpha_val),
                    anchor="ls",
                )
                blur_r = max(1, int(round((12 * (height / 1080.0)) + glow_bonus * 0.5)))
                glow_blurred = glow_img.filter(ImageFilter.GaussianBlur(radius=blur_r))
                gx = draw_x - glow_pad
                gy = draw_y - int(round(active_font_size * 1.35)) - glow_pad
                im.alpha_composite(glow_blurred, (gx, gy))

            elif shadow_pct > 0:
                draw.text((draw_x, draw_y+round(4*height/1080)), m["displayText"], font=active_font,
                          fill=_hex_to_rgba("#000000", .69 * alpha_val), anchor="ls")

            draw.text(
                (draw_x, draw_y),
                m["displayText"],
                font=active_font,
                fill=_hex_to_rgba(glow_color, alpha_val),
                stroke_width=outline_w,
                stroke_fill=_hex_to_rgba(outline_color, alpha_val),
                anchor="ls",
            )

    if style.get("progress_bar") and progress_ratio is not None:
        p_color = style.get("progress_color", "#D4FF3F")
        bar_h = max(6, int(round(12 * (height / 1080.0))))
        draw.rectangle((0, height - bar_h, int(width * max(0.0, min(1.0, progress_ratio))), height), fill=p_color)

    return im


def render_caption_frame(
    block: Dict[str, Any],
    active_idx: Optional[int],
    style: Dict[str, Any],
    width: int,
    height: int,
    progress_ratio: Optional[float] = None,
) -> str:
    """
    Renders a single customized caption state frame to a temp PNG file (public helper).
    """
    im = render_caption_image(block, active_idx, style, width, height, progress_ratio=progress_ratio)
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    im.save(path, "PNG")
    return path


def render_caption_block_image(
    block: Dict[str, Any],
    style: Dict[str, Any],
    width: int,
    height: int,
) -> str:
    return render_caption_frame(block, None, style, width, height)


def _find_active_block_and_word(
    blocks: List[Dict[str, Any]],
    effective_time: float,
    anim_type: str,
    height: int,
):
    """Finds active caption block (with <350ms pause bridging) and active word/per-word animation states."""
    active_block = None
    for idx, b in enumerate(blocks):
        b_start = b.get("start", 0.0)
        b_end = b.get("end", 0.0)
        if b_end <= b_start:
            continue
        next_b = blocks[idx + 1] if idx + 1 < len(blocks) else None
        bridge_end = next_b["start"] if (next_b and (next_b["start"] - b_end) < 0.35) else b_end
        if b_start <= effective_time < bridge_end:
            active_block = b
            break

    if active_block is None:
        return None, None, None, None

    words = [w for w in active_block.get("words", []) if w.get("type", "word") == "word"]
    if not words:
        return active_block, None, (1.0, 0, 1.0, 0.0), None

    active_idx = None
    active_word = None
    for w_idx, w in enumerate(words):
        w_start = w.get("start", active_block["start"])
        next_start = words[w_idx + 1].get("start", w_start) if (w_idx + 1 < len(words)) else float("inf")
        if w_start <= effective_time < next_start:
            active_idx = w_idx
            active_word = w
            break

    word_states = None
    if anim_type in ("pop","bounce","hormozi","glow_pulse","slide_up","zoom_in","fade",
                     "marker","karaoke","none","word_slide_in"):
        word_states = {}
        for w_idx, w in enumerate(words):
            w_start = w.get("start", active_block["start"])
            if effective_time < w_start:
                continue
            w_dur = max(0.06, w.get("end", w_start + 0.2) - w_start)
            word_states[w_idx] = (
                compute_word_animation_state(anim_type, effective_time-w_start, w_dur, height)
                if w_idx == active_idx or anim_type == "word_slide_in" else (1., 0, 1., 0.)
            )

    if active_idx is None and word_states is None:
        active_idx, active_word = 0, words[0]
    if active_idx is None or active_word is None:
        return active_block, None, (1.0, 0, 1.0, 0.0), word_states

    elapsed = effective_time - active_word.get("start", effective_time)
    word_dur = max(0.06, active_word.get("end", active_word.get("start", 0.0) + 0.2) - active_word.get("start", 0.0))
    anim_state = compute_word_animation_state(anim_type, elapsed, word_dur, height)
    return active_block, active_idx, anim_state, word_states


def _stream_caption_frames_to_ffmpeg(
    proc: subprocess.Popen,
    blocks: List[Dict[str, Any]],
    style: Dict[str, Any],
    res_x: int,
    res_y: int,
    duration: float,
    fps: int,
    progress_callback: Optional[Callable[[str, str, float], None]] = None,
) -> None:
    """Streams exact frame-aligned RGBA frames to FFmpeg with idle/settled frame caching."""
    total_frames = max(1, int(math.ceil(duration * fps)))
    anim_type = style.get("animation", "pop") or "pop"
    shift_sec = float(style.get("timing_shift_ms", 0) or 0) / 1000.0
    show_prog = bool(style.get("progress_bar"))

    timed = style.get("keyword_scale") or word_motion(style, style.get("font_family"))
    last_key = None
    last_bytes = None
    blank_bytes = Image.new("RGBA", (res_x, res_y), (0, 0, 0, 0)).tobytes()
    report_step = max(1, fps // 3)

    assert proc.stdin is not None
    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            eff_t = t + shift_sec
            prog_ratio = (t / duration) if (show_prog and duration > 0) else None
            prog_px = int(res_x * prog_ratio) if prog_ratio is not None else -1

            block, active_idx, anim_state, word_states = _find_active_block_and_word(blocks, eff_t, anim_type, res_y)
            if block is None and not show_prog:
                proc.stdin.write(blank_bytes)
            else:
                block_id = block.get("id") if block is not None else None
                ws_key = tuple(sorted(word_states.items())) if word_states is not None else None
                # Per-font animations use the media time even between active word changes.
                pair_time = eff_t if timed else None
                key = (block_id, active_idx, anim_state, ws_key, prog_px, pair_time)
                if key != last_key or last_bytes is None:
                    im = render_caption_image(
                        block,
                        active_idx,
                        style,
                        res_x,
                        res_y,
                        progress_ratio=prog_ratio,
                        anim_state=anim_state,
                        word_states=word_states,
                        frame_time=pair_time,
                    )
                    last_bytes = im.tobytes()
                    last_key = key

                proc.stdin.write(last_bytes)

            if progress_callback and (frame_idx % report_step == 0 or frame_idx == total_frames - 1):
                pct = 5.0 + ((frame_idx + 1) / float(total_frames)) * 90.0
                try:
                    progress_callback(
                        "rendering",
                        f"Rendering frame {frame_idx + 1} / {total_frames} ({t:.1f}s / {duration:.1f}s)...",
                        pct,
                    )
                except Exception:
                    pass

        if progress_callback:
            try:
                progress_callback("finalizing", "Finalizing & muxing video container...", 96.0)
            except Exception:
                pass
    finally:
        if proc.stdin is not None:
            try:
                proc.stdin.flush()
            except Exception:
                pass
            try:
                proc.stdin.close()
            except Exception:
                pass
            proc.stdin = None


class LocalRenderer:
    @staticmethod
    def render_mp4(
        video_path: str,
        output_path: str,
        caption_blocks: List[Dict[str, Any]],
        style: Dict[str, Any],
        aspect_ratio: str = "9:16",
        framing: str = "fit",
        resolution_preset: str = "0",
        quality_preset: str = "high",
        range_from: float = 0.0,
        range_to: Optional[float] = None,
        fps: int = 30,
        progress_callback: Optional[Callable[[str, str, float], None]] = None,
        sfx_track=None,
        include_audio: bool = True,
    ) -> str:
        """
        Renders complete video with burned-in kinetic customized subtitles and framing.
        Uses frame-accurate raw RGBA streaming so animations match preview with zero drift.
        """
        aspect_map = {
            "9:16": (1080, 1920),
            "1:1": (1080, 1080),
            "4:5": (1080, 1350),
            "16:9": (1920, 1080),
        }
        res_x, res_y = aspect_map.get(aspect_ratio, (1080, 1920))

        if resolution_preset == "720":
            factor = 720 / min(res_x, res_y)
            res_x = int(res_x * factor)
            res_y = int(res_y * factor)
            res_x -= res_x % 2
            res_y -= res_y % 2

        blocks = filter_blocks_by_range(caption_blocks, range_from, range_to)
        blocks = sorted(blocks, key=lambda b: b.get("start", 0.0))

        if framing == "fill":
            base_filter = f"[0:v]scale={res_x}:{res_y}:force_original_aspect_ratio=increase,crop={res_x}:{res_y}[bg]"
        elif framing == "blur":
            base_filter = (
                f"[0:v]scale={res_x}:{res_y}:force_original_aspect_ratio=increase,crop={res_x}:{res_y},boxblur=20:5[blur_bg];"
                f"[0:v]scale={res_x}:{res_y}:force_original_aspect_ratio=decrease[fg];"
                f"[blur_bg][fg]overlay=(W-w)/2:(H-h)/2[bg]"
            )
        else:
            base_filter = f"[0:v]scale={res_x}:{res_y}:force_original_aspect_ratio=decrease,pad={res_x}:{res_y}:(ow-iw)/2:(oh-ih)/2:color=black[bg]"

        crf_map = {"max": "18", "high": "22", "small": "28"}
        crf = crf_map.get(quality_preset, "22")

        cmd = ["ffmpeg", "-loglevel", "error", "-y"]
        if range_from > 0:
            cmd.extend(["-ss", str(range_from)])
        if range_to is not None:
            cmd.extend(["-t", str(range_to - range_from)])
        cmd.extend(["-i", video_path])

        if not blocks and not style.get("progress_bar"):
            filter_complex = f"{base_filter};[bg]null[out]"
            cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "[out]",
                *(["-map","0:a?"] if include_audio else ["-an"]),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", crf,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                output_path,
            ])
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if res.returncode != 0:
                raise RuntimeError(f"FFmpeg render failed: {res.stderr.decode('utf-8', errors='ignore')}")
            return output_path

        meta_dur = float(get_media_metadata(video_path).get("duration", 0.0) or 0.0)
        if range_to is not None:
            total_dur = max(0.1, range_to - range_from)
        elif meta_dur > range_from:
            total_dur = max(0.1, meta_dur - range_from)
        else:
            total_dur = max([b.get("end", 0.0) for b in blocks] + [1.0])

        with tempfile.TemporaryDirectory() as tmp:
            cmd.extend([
                "-f", "rawvideo",
                "-pix_fmt", "rgba",
                "-s", f"{res_x}x{res_y}",
                "-r", str(fps),
                "-i", "pipe:0",
            ])
            graph = f"{base_filter};[bg][1:v]overlay=0:0:shortest=1[out]"
            audio = "0:a?"
            if include_audio and sfx_track:
                stem = os.path.join(tmp, "effects.wav")
                if make_stem(stem, sfx_track, range_from, total_dur):
                    cmd.extend(["-i", stem])
                    graph += ";" + mix_filter(2)
                    audio = "[mixed]"
            cmd.extend([
                "-filter_complex", graph,
                "-map", "[out]",
                *(["-map",audio] if include_audio else ["-an"]),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", crf,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                output_path,
            ])

            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            _stream_caption_frames_to_ffmpeg(proc, blocks, style, res_x, res_y, total_dur, fps, progress_callback=progress_callback)
            _, stderr_bytes = proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg render failed: {stderr_bytes.decode('utf-8', errors='ignore')}")
        return output_path

    @staticmethod
    def render_transparent_mov(
        output_path: str,
        caption_blocks: List[Dict[str, Any]],
        style: Dict[str, Any],
        duration: float,
        aspect_ratio: str = "9:16",
        range_from: float = 0.0,
        range_to: Optional[float] = None,
        fps: int = 30,
        progress_callback: Optional[Callable[[str, str, float], None]] = None,
    ) -> str:
        """
        Renders a transparent QuickTime MOV overlay (PNG codec with alpha channel)
        with frame-accurate kinetic animations and zero timing drift.
        """
        aspect_map = {
            "9:16": (1080, 1920),
            "1:1": (1080, 1080),
            "4:5": (1080, 1350),
            "16:9": (1920, 1080),
        }
        res_x, res_y = aspect_map.get(aspect_ratio, (1080, 1920))

        actual_dur = max(0.1, (range_to - range_from) if range_to is not None else duration)
        blocks = filter_blocks_by_range(caption_blocks, range_from, range_to)
        blocks = sorted(blocks, key=lambda b: b.get("start", 0.0))

        cmd = [
            "ffmpeg", "-loglevel", "error", "-y",
            "-f", "rawvideo",
            "-pix_fmt", "rgba",
            "-s", f"{res_x}x{res_y}",
            "-r", str(fps),
            "-i", "pipe:0",
            "-t", str(actual_dur),
            "-c:v", "png",
            "-pix_fmt", "rgba",
            output_path,
        ]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        _stream_caption_frames_to_ffmpeg(proc, blocks, style, res_x, res_y, actual_dur, fps, progress_callback=progress_callback)
        _, stderr_bytes = proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg transparent MOV failed: {stderr_bytes.decode('utf-8', errors='ignore')}")
        return output_path
