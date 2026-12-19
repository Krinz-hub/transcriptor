"""Two-font captions. Keep layout and timing in step with static/js/pairs.js."""
from functools import lru_cache
import math
from pathlib import Path
import re

from src.export.motion import draw_motion, word_motion
from PIL import ImageDraw, ImageFont

from src.export.shine import draw_shine
from src.export.studio_glow import draw_studio


FONT_DIR = Path(__file__).resolve().parents[2] / "data" / "custom_fonts"
FACES = {
    "Inter Tight Medium": ("InterTight.ttf", 500),
    "Inter Tight ExtraBold": ("InterTight.ttf", 800),
    "Inter": ("Inter-Bold.ttf", None),
    # Poster pairs match the packaged browser fonts in static/js/pairs.js.
    "Open Sauce Sans": ("OpenSauceSans.ttf", None),
    "Peace Sans": ("PeaceSans.ttf", None),
    "Tempting": ("Italianno.ttf", None),
    "Recoleta": ("DMSerifDisplay.ttf", None),
    "Berthold": ("LilitaOne.ttf", None),
    "Proxima Nova Condensed": ("RobotoCondensed.ttf", None),
    "Sailors": ("BebasNeue.ttf", None),
    "Avant Garde Gothic": ("Poppins.ttf", None),
    "Cooper BT": ("Caprasimo.ttf", None),
    "Citadel Script": ("PinyonScript.ttf", None),
    "Helvetica Now": ("InterTight.ttf", 800),
    "Times New Roman MT": ("Tinos-BoldItalic.ttf", None),
    "Tinos": ("Tinos-BoldItalic.ttf", None),
    "Playfair Display": ("PlayfairDisplay.ttf", 700),
    "Montserrat": ("Montserrat.ttf", 800),
    "Montserrat Black": ("Montserrat.ttf", 900),
    "Kalam": ("Kalam.ttf", None),
    "Anton": ("Anton.ttf", None),
    "Bebas Neue": ("BebasNeue.ttf", None),
}


@lru_cache(maxsize=96)
def face(name, px):
    path, weight = FACES[name]
    font = ImageFont.truetype(str(FONT_DIR / path), size=max(1, px))
    if weight:
        font.set_variation_by_axes([weight])
    return font


def focus_index(words, style):
    manual = next((i for i, w in enumerate(words) if w.get("is_highlight") is True), None)
    if manual is not None:
        return manual
    skip = set(style.get("skip_words", "").split())
    for i in reversed(range(len(words))):
        token = re.sub("[^a-z0-9]", "", words[i]["text"].lower())
        if token and token not in skip:
            return i
    return len(words) - 1


def beat(time, start, duration):
    return min(1.0, max(0.0, (time - start) / max(.001, duration)))


def draw_pair(image, block, style, time):
    words = [w for w in block["words"] if w.get("type", "word") == "word"]
    if not words:
        return
    key = focus_index(words, style)
    mode = style["animation"]
    if mode == "studio_glow":
        return draw_studio(image, words, key, style, time, face)
    width, height = image.size
    draw = ImageDraw.Draw(image)
    size = height * .044 * style["font_size"] / 100
    poster = style.get("poster", False)
    limit = width * .84
    items = []
    for i, word in enumerate(words):
        hero = i == key
        name = style["keyword_font" if hero else "font_family"]
        upper = name in ("Anton", "Bebas Neue", "Sailors", "Berthold") or (hero and mode == "tape")
        text = word["text"].upper() if upper else word["text"]
        items.append(dict(word=word, hero=hero, name=name, text=text))

    def measure(lines):
        for item in items:
            px = max(1, round(size * (style["keyword_scale"] if item["hero"] else 1)))
            item["px"] = px
            font = face(item["name"], px)
            item["width"] = font.getlength(item["text"])
            if poster:
                left, top, right, bottom = font.getbbox(item["text"], anchor="ms")
                item["width"] = max(item["width"], -2 * left, 2 * right)
                item["above"], item["below"] = -top, bottom
        metrics = []
        for line in lines:
            width = sum(m["width"] for m in line) + (len(line) - 1) * size * .28
            height = max(m["px"] for m in line) * .94
            ascent = height * .84
            if poster:
                ascent = max(m["above"] for m in line)
                height = ascent + max(0, max(m["below"] for m in line))
            metrics.append((width, height, ascent))
        return metrics

    lines = [items]
    metrics = measure(lines)
    if len(items) > 1 and (mode in ("slam", "echo", "drift", "shine") or metrics[0][0] > limit):
        split = key or 1
        lines = [items[:split], items[split:]]
        metrics = measure(lines)
    widest = max(w for w, _, _ in metrics)
    if widest > limit:
        size *= limit / widest
        metrics = measure(lines)
    gap = .17 if poster else .04 if mode == "shine" else .29
    total = sum(h for _, h, _ in metrics) + (len(lines)-1) * gap * size
    y = min(height*.95-total, max(height*.05, height*style["position_y"]/100-total/2))

    for line, (line_width, line_height, ascent) in zip(lines, metrics):
        x = (width-line_width)/2
        baseline = y + ascent
        for item in line:
            word, hero, text = item["word"], item["hero"], item["text"]
            px, w = item["px"], item["width"]
            mid = x + w/2
            x += w + size*.28
            if time < word["start"]:
                continue
            custom = word_motion(style, item["name"])
            if custom:
                color = style["active_color" if hero else "text_color"]
                draw_motion(image, custom, word, time, text, mid, baseline,
                            face(item["name"], px), color, style,
                            outline=max(1, px * (.018 if poster else .045)),
                            box=hero and mode == "tape" and custom != "highlight")
                continue
            t = beat(time, word["start"], max(.065, min(.24, (word["end"]-word["start"])*.78)))
            ease = 1 - (1-t)**3
            dy, scale, alpha = 0, 1, 1
            if mode == "lift":
                alpha, dy = .12+.88*ease, .32*px*(1-ease)
            elif mode == "slam":
                dy = .23*px*(1-ease)
                alpha = .12+.88*ease
                if hero:
                    scale = .68+.32*ease+.12*math.sin(math.pi*t)
            elif mode == "drift":
                phrase = 1 - (1-beat(time, word["start"], min(.32, (word["end"]-word["start"])*.8)))**3
                alpha, dy = .16+.84*phrase, (1 if hero else -1)*size*.28*(1-phrase)
            elif mode in ("echo", "ink", "tape", "shine"):
                dy = px*(.23 if hero else .32)*(1-ease)
                scale = .84 + .16*ease + .045*math.sin(math.pi*t)
                alpha = .45 + .55*ease

            font = face(item["name"], round(px*scale))
            color = style["active_color" if hero else "text_color"]
            text_y = baseline + dy
            if mode == "shine" and hero:
                sweep = beat(time, word["start"], min(.58, max(.15, (word["end"]-word["start"])*1.15)))
                draw_shine(image, text, font, mid, text_y, w*scale, color, sweep, style["glow_percent"]/100)
                continue
            if mode == "echo" and t < 1:
                for n in range(2 if hero else 1, 0, -1):
                    opacity = (1-t)*(.65 if hero else .48)/n
                    draw.text((mid, text_y+n*px*.18*(1-t)), text, anchor="ms", font=font,
                              fill=(0, 0, 0, 0), stroke_width=max(1, round(px*.018)),
                              stroke_fill=style["active_color"] + f"{round(opacity*255):02x}")
            if mode == "ink" and hero and t > 0:
                curve = [(mid-w/2+w*u, baseline+px*(.17-.07*math.sin(math.pi*u)))
                         for u in (ease*i/24 for i in range(25))]
                draw.line(curve, fill=color, width=max(1, round(px*.047)))
            fill = "#ffffff" if mode == "tape" else color
            draw.text((mid, text_y+px*.045), text, anchor="ms", font=font,
                      fill=(0, 0, 0, round(185*alpha)))
            draw.text((mid, text_y), text, anchor="ms", font=font,
                      fill=fill + f"{round(alpha*255):02x}",
                      stroke_width=max(1, round(px * (.009 if poster else .0225))),
                      stroke_fill=(16, 16, 20, round(168*alpha)))
            if mode == "tape" and hero and t > 0:
                pad = px*.11
                left, top = round(mid-w/2-pad), round(baseline-.87*px)
                right = left + round((w+2*pad)*ease)
                bottom = round(baseline+.17*px)
                if right > left:
                    strip = image.crop((left, top, right, bottom))
                    tape = ImageDraw.Draw(strip)
                    tape.rectangle((0, 0, strip.width, strip.height), fill=color)
                    tape.text((mid-left, text_y-top), text, anchor="ms", font=font, fill="#121217")
                    image.paste(strip, (left, top))
        y += line_height+gap*size
