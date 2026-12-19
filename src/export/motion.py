"""Per-font entrance effects, mirrored by static/js/motion.js."""

from math import ceil, cos, pi, sin

from PIL import Image, ImageDraw, ImageFilter

EFFECTS = frozenset("""
pop bounce spring slam zoom_in zoom_out rise drop left right tilt flip
shake stretch fade blur typewriter wipe echo glow highlight karaoke underline glitch
""".split())


def word_motion(style, face):
    effect = style.get("font_motions", {}).get(face, style.get("word_motion"))
    return effect if effect == "off" or effect in EFFECTS else None


def motion_frame(effect, word, time):
    age = time - word["start"]
    if age < 0:
        return None
    duration = max(0.04, word["end"] - word["start"])
    span = duration if effect == "karaoke" else min(0.36, duration * 0.86)
    t = min(1.0, age / span)
    rest, wave = 1 - t, sin(pi * t)
    decay = rest**3
    x = y = angle = 0.0
    sx = sy = alpha = 1.0
    if effect == "pop":
        sx = sy = 1 - 0.36 * decay + 0.15 * wave
    elif effect == "bounce":
        y = -0.39 * abs(sin(2 * pi * t)) * rest
    elif effect == "spring":
        sx = sy = 1 - 0.43 * cos(3 * pi * t) * rest**2
    elif effect == "slam":
        y = -0.38 * decay + 0.09 * wave
        sx = sy = 1 + 0.18 * decay - 0.08 * wave
    elif effect == "zoom_in":
        sx = sy = 1 - 0.64 * rest**2
    elif effect == "zoom_out":
        sx = sy = 1 + 0.18 * rest**2
        alpha = 1 - 0.65 * decay
    elif effect == "rise":
        y, alpha = 0.53 * decay, 1 - 0.82 * decay
    elif effect == "drop":
        y, alpha = -0.58 * decay, 1 - 0.82 * decay
    elif effect in ("left", "right"):
        x, alpha = (0.64 if effect == "left" else -0.64) * decay, 1 - 0.8 * decay
    elif effect == "tilt":
        angle = -10 * decay + 2 * wave
        sx = sy = 1 - 0.24 * decay
    elif effect == "flip":
        sy = 1 - 0.85 * decay + 0.12 * wave
    elif effect == "shake":
        x = 0.13 * sin(t * 6 * pi) * rest
    elif effect == "stretch":
        sx, sy = 1 - 0.48 * decay, 1 + 0.27 * decay
    elif effect == "fade":
        alpha = 0.12 + 0.88 * t
    elif effect == "blur":
        alpha = 1 - 0.6 * decay
    elif effect == "echo":
        y = 0.22 * decay
    elif effect == "glow":
        sx = sy = 1 + 0.05 * wave
    elif effect == "glitch":
        x = 0.07 * sin(t * 8 * pi) * rest
    return t, x, y, sx, sy, angle, alpha


def draw_motion(
    image,
    effect,
    word,
    time,
    text,
    mid,
    baseline,
    font,
    color,
    style,
    *,
    outline=0,
    box=False,
    glow=0,
):
    state = motion_frame(effect, word, time)
    if not state or not text:
        return
    t, x, y, sx, sy, angle, alpha = state
    px = font.size
    width = font.getlength(text)
    accent = style["active_color"]
    ink = style["text_color"] if accent.lower() == color.lower() else accent
    if ink.lower() == color.lower():
        ink = "#ffca55"
    # Work on a word-sized transparent layer. Its center is the animation pivot.
    left, top, right, bottom = font.getbbox(text, anchor="ms")
    pad = px * (0.84 if glow or effect == "glow" else 0.4)
    cx = ceil(max(-left, right, width / 2) + pad)
    cy = ceil(max(-top - 0.35 * px, bottom + 0.35 * px, 0.6 * px) + pad)
    base = cy + 0.35 * px
    layer = Image.new("RGBA", (cx * 2, cy * 2))
    draw = ImageDraw.Draw(layer)
    if box or (effect == "highlight" and time < word["end"]):
        draw.rounded_rectangle(
            (
                cx - width / 2 - 0.1 * px,
                base - 0.9 * px,
                cx + width / 2 + 0.1 * px,
                base + 0.26 * px,
            ),
            radius=0.1 * px,
            fill=accent,
        )
        rgb = int(accent[1:], 16)
        brightness = (rgb >> 16) * 0.299 + ((rgb >> 8) & 255) * 0.587 + (rgb & 255) * 0.114
        color = "#101014" if brightness > 145 else "#ffffff"
    if effect in ("echo", "glitch") and t < 1:
        opacity = f"{round(255*.68*(1-t)):02x}"
        if effect == "echo":
            for n in (1, 2):
                draw.text(
                    (cx, base + n * 0.15 * px * (1 - t)),
                    text,
                    anchor="ms",
                    font=font,
                    fill="#00000000",
                    stroke_width=max(1, round(0.014 * px)),
                    stroke_fill=ink + opacity,
                )
        else:
            shift = 0.11 * px * (1 - t)
            for offset, tint in [(-shift, "#ff3567"), (shift, "#39eeff")]:
                draw.text(
                    (cx + offset, base + offset * 0.25),
                    text,
                    anchor="ms",
                    font=font,
                    fill=tint + opacity,
                )
    pulse = 0.45 * sin(pi * t) if effect == "glow" and t < 1 else 0
    if glow or pulse:
        halo = Image.new("L", layer.size)
        ImageDraw.Draw(halo).text((cx, base), text, anchor="ms", font=font, fill=240)
        layer.paste(
            color,
            (0, 0, *layer.size),
            halo.filter(ImageFilter.GaussianBlur(px * (pulse + (glow or 0.075)) * 0.5)),
        )
    else:
        draw.text((cx, base + 0.045 * px), text, anchor="ms", font=font, fill="#000000dd")
    draw.text(
        (cx, base),
        text,
        anchor="ms",
        font=font,
        fill=color,
        stroke_width=round(outline / 2),
        stroke_fill="#101014b8",
    )
    if effect == "underline":
        draw.rectangle(
            (cx - width / 2, base + 0.15 * px, cx - width / 2 + width * t, base + 0.205 * px),
            fill=ink,
        )
    elif effect == "karaoke":
        mask = Image.new("L", layer.size)
        ImageDraw.Draw(mask).text((cx, base), text, anchor="ms", font=font, fill=255)
        mask.paste(0, (round(cx - width / 2 + width * t), 0, layer.width, layer.height))
        layer.paste(ink, (0, 0, *layer.size), mask)
    elif effect in ("wipe", "typewriter") and t < 1:
        count = 1 + int(len(text) * t)
        if effect == "wipe" or count < len(text):
            reveal = width * max(0.04, t) if effect == "wipe" else font.getlength(text[:count])
            layer.paste(
                (0, 0, 0, 0), (round(cx - width / 2 + reveal), 0, layer.width, layer.height)
            )
    elif effect == "blur" and t < 1:
        layer = layer.filter(ImageFilter.GaussianBlur(px * 0.105 * (1 - t) ** 2))
    if alpha < 1:
        layer.putalpha(layer.getchannel("A").point(lambda a: a * alpha))
    if sx != 1 or sy != 1:
        dims = max(1, round(layer.width * sx)), max(1, round(layer.height * sy))
        layer = layer.resize(dims, Image.Resampling.BILINEAR)
    if angle:
        layer = layer.rotate(-angle, Image.Resampling.BICUBIC, expand=True)
    image.alpha_composite(
        layer,
        (
            round(mid + x * px - layer.width / 2),
            round(baseline + (y - 0.35) * px - layer.height / 2),
        ),
    )
