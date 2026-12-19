"""A two-radius halo and diagonal highlight composited within the keyword bounds."""
from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter


@lru_cache(maxsize=12)
def _masks(text, font):
    px = font.size
    pad = math.ceil(px * .85)
    left, top, right, bottom = font.getbbox(text, anchor="ms")
    left -= pad
    top -= pad
    mask = Image.new("L", (right + pad - left, bottom + pad - top))
    ImageDraw.Draw(mask).text((-left, -top), text, fill=255, anchor="ms", font=font)
    halo = mask.filter(ImageFilter.GaussianBlur(px * .24))
    core = mask.filter(ImageFilter.GaussianBlur(px * .085))
    edge = mask.filter(ImageFilter.MaxFilter(3))
    return left, top, mask, halo, core, edge


def draw_shine(image, text, font, x, y, width, color, sweep, glow):
    left, top, mask, halo, core, edge = _masks(text, font)
    px = font.size
    origin = round(x + left), round(y + top)
    power = glow * (.84 + .16 * math.sin(math.pi * sweep))
    layer = Image.new("RGBA", mask.size, color)
    if power:
        for blur in (halo, core):
            layer.putalpha(blur.point(lambda a: a * power))
            image.alpha_composite(layer, origin)
    layer = Image.new("RGBA", mask.size, "white")
    layer.putalpha(edge.point(lambda a: a * .26))
    image.alpha_composite(layer, origin)

    # Evaluate the stripe on the glyph area only, keeping its diagonal edge
    # independent of the size of the video or the length of the word.
    bounds = mask.getbbox()
    if not bounds:
        return
    l, t, r, b = bounds
    dx = np.arange(left+l, left+r, dtype=np.float32)[None, :]
    dy = np.arange(top+t, top+b, dtype=np.float32)[:, None]
    center = (sweep-.5) * (width+px*1.32)
    position = .5 + ((dx-center)*.82 + (dy+.35*px)*.2) / (px*(.82**2+.2**2))
    stripe = np.interp(position, (0, .43, .5, .6, 1), (0, .30, .72, .30, 0))
    sheen = np.clip((-dy/px-.256)/.544, 0, 1) * .345
    mix = (1-(1-sheen)*(1-stripe))[:, :, None]
    base = np.array(ImageColor.getrgb(color)[:3], dtype=np.float32)
    letters = Image.fromarray((base+(255-base)*mix).astype(np.uint8))
    letters.putalpha(mask.crop(bounds))
    image.alpha_composite(letters, (origin[0]+l, origin[1]+t))
