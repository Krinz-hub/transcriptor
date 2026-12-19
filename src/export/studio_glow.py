"""Word reveals for Studio Glow. Keep timings in sync with static/js/studio-glow.js."""
from functools import lru_cache
from math import ceil

from src.export.motion import draw_motion, word_motion
from PIL import Image, ImageDraw, ImageFilter


@lru_cache(maxsize=48)
def _sprite(text, font, color, glow):
    """Keep the two blurs off the per-frame path. Offsets are relative to the baseline."""
    size = font.size
    pad = ceil(size * (.79 if glow else .26))
    left, top, right, bottom = font.getbbox(text, anchor="ms")
    mask = Image.new("L", (right-left+2*pad, bottom-top+2*pad))
    ImageDraw.Draw(mask).text((pad-left, pad-top), text, anchor="ms", font=font, fill=255)
    sprite = Image.new("RGBA", mask.size)

    def layer(tint, radius, opacity, offset=0):
        ink = Image.new("RGBA", mask.size, tint)
        alpha = mask.filter(ImageFilter.GaussianBlur(size*radius)) if radius else mask
        ink.putalpha(alpha.point(lambda a: opacity*a) if opacity != 1 else alpha)
        sprite.alpha_composite(ink, (0, offset))

    layer("black", .075, .92, max(1, round(size*.055)))
    layer("black", .03, .66, max(1, round(size*.025)))
    if glow:
        layer(color, .25, .94*glow)
        layer(color, .105, .98*glow)
    layer(color, 0, 1)
    return sprite, left-pad, top-pad


def draw_studio(image, words, key, style, time, face):
    width, height = image.size
    white = style["text_color"]
    # The first words in a long phrase cut directly to one another.
    # Reserve the final one or two lead-ins for the stacked reveal.
    texts = [w["text"].strip(".,!?;:…") or w["text"] for w in words]
    plain = not words[key].get("is_highlight") and (
        (len(words) == 1 and len(texts[0]) < 7) or
        words[-1]["end"] - words[0]["start"] < .7 or
        texts[key].lower() in style.get("skip_words", "").split()
    )
    first = max(0, key - 2)
    if key >= 2 and texts[key-2].lower() in ("no", "just", "bas", "sirf"):
        first = key-1
    base = height * .039 * style["font_size"]/100
    body = face(style["font_family"], max(1, round(base*(1.23 if key-first == 1 else 1))))
    heavy = face(style["keyword_font"], max(1, round(base*style["keyword_scale"])))
    anchor = height*style["position_y"]/100
    limit = width*.84

    def stamp(i, font, x, y, scale, accent=False, cut=False):
        elapsed = time-words[i]["start"]
        if elapsed < 0:
            return
        name = style["keyword_font" if accent or cut else "font_family"]
        custom = word_motion(style, name)
        if custom:
            draw_motion(image, custom, words[i], time, texts[i], x, y,
                        face(name, round(font.size * scale)),
                        style["active_color"] if accent else white, style,
                        glow=style.get("glow_percent", 90)*.003 if accent else 0)
            return
        duration = min(.22, max(.065, (words[i]["end"]-words[i]["start"])*.79))
        t = min(1, elapsed/duration)
        ease = 1-(1-t)**3
        alpha = 1 if cut else min(1, .22+ease*1.5)
        if accent:
            scale *= .93+.07*ease
        elif not cut:
            y += (1-ease)*font.size*.68*scale
        sprite, dx, dy = _sprite(texts[i], font, style["active_color"] if accent else white,
                                 style.get("glow_percent", 90)/100 if accent else 0)
        dims = (max(1, round(sprite.width*scale)), max(1, round(sprite.height*scale)))
        ink = sprite.resize(dims, Image.Resampling.BILINEAR)
        if alpha < 1:
            ink.putalpha(ink.getchannel("A").point(lambda a: a*alpha))
        image.alpha_composite(ink, (round(x+dx*scale), round(y+dy*scale)))

    if plain or time < words[first]["start"]:
        active = max((i for i, w in enumerate(words) if w["start"] <= time), default=0)
        font = face(style["keyword_font"], round(base*1.26))
        scale = min(1, limit/max(1, font.getlength(texts[active])))
        stamp(active, font, width/2, anchor+font.size*.35*scale, scale, cut=True)
        return

    gap = body.size*.20
    widths = [body.getlength(t) for t in texts]
    def span(indices):
        return sum(widths[i] for i in indices) + max(0, len(indices)-1)*gap

    above = range(first, key)
    below = range(key+1, len(words))
    fit = min(1, limit/max(1, span(above), heavy.getlength(texts[key]), span(below)))
    age = max(0, time-words[key]["start"])
    zoom = .885+.115*(1-(1-min(1, age/.58))**2)
    scale = fit if word_motion(style, style["font_family"]) else fit*zoom
    accent_scale = fit if word_motion(style, style["keyword_font"]) else fit*zoom

    def center(s):
        y = anchor + heavy.size*s*(.66 if above else .34 if not below else .07)
        return min(y, height*.98-body.size*s*1.38) if below else y

    baseline = center(scale)
    clearance = .18 if any(c in "gjpqy" for i in above for c in texts[i]) else 0
    for indices, y in [(above, baseline-heavy.size*scale*(.79+clearance)),
                       (below, baseline+body.size*scale*1.12)]:
        x = width/2 - span(indices)*scale/2
        for i in indices:
            stamp(i, body, x+widths[i]*scale/2, y, scale)
            x += (widths[i]+gap)*scale
    stamp(key, heavy, width/2, center(accent_scale), accent_scale, accent=True)
