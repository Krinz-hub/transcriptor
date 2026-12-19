"""Exercise keyword selection, font pairing, safe margins and the exported light sweep."""
import pytest
from PIL import ImageChops

from src.export.pairs import focus_index
from src.export.renderer import render_caption_image


def block(text):
    return {"start": 0, "end": 1.5, "words": [
        {"text": word, "start": i*.35, "end": (i+1)*.35}
        for i, word in enumerate(text.split())
    ]}


def test_hinglish_emphasis():
    words = block("Ye video editing hai.")["words"]
    style = {"skip_words": "ye hai"}
    assert focus_index(words, style) == 2
    words[1]["is_highlight"] = True
    assert focus_index(words, style) == 1


@pytest.mark.parametrize("mode,base,accent", [
    ("shine", "Inter", "Montserrat Black"),
    ("ink", "Inter", "Kalam"),
    ("slam", "Montserrat", "Anton"),
    ("drift", "Montserrat", "Playfair Display"),
    ("lift", "Inter", "Times New Roman MT"),
    ("echo", "Inter", "Bebas Neue"),
    ("tape", "Bebas Neue", "Montserrat"),
])
def test_animated_pair(mode, base, accent):
    style = dict(animation=mode, font_family=base, keyword_font=accent,
                 keyword_scale=1.8, font_size=130, position_y=85,
                 active_color="#6966ff", text_color="#ffffff", glow_percent=85)
    def render(t):
        return render_caption_image(block("all done automatically"), 2, style, 540, 960, frame_time=t)

    start = render(.02)
    mid = render(.87)
    end = render(1.4)
    assert ImageChops.difference(start, end).getbbox(alpha_only=False)
    assert end.getpixel((0, 0))[3] == 0
    left, top, right, bottom = end.getchannel("A").point(lambda a: 255 if a > 100 else 0).getbbox()
    assert 0 < left < right < 540
    assert 0 < top < bottom < 960
    if mode == "shine":
        assert ImageChops.difference(mid, end).getbbox(alpha_only=False)
        style["glow_percent"] = 0
        assert render(1.4).getchannel("A").getbbox()[0] > end.getchannel("A").getbbox()[0]


def test_studio_reveals_on_speech_then_zooms():
    style = dict(animation="studio_glow", font_family="Inter Tight Medium",
                 keyword_font="Inter Tight ExtraBold", keyword_scale=1.65,
                 skip_words="in the", font_size=100, position_y=54,
                 active_color="#6462ff", text_color="#ffffff", glow_percent=94)
    phrase = block("all done automatically")

    def frame(t):
        return render_caption_image(phrase, 0, style, 360, 640, frame_time=t)

    def blue_bounds(image):
        red, _, blue, alpha = image.split()
        return ImageChops.multiply(ImageChops.subtract(blue, red), alpha).point(
            lambda px: 255 if px > 80 else 0).getbbox()

    assert frame(.3).getbbox()[2] < 180  # space reserved for the second word
    assert frame(.66).getbbox()[2] > 180
    assert blue_bounds(frame(.66)) is None
    early = blue_bounds(frame(.77))
    settled = blue_bounds(frame(1.32))
    assert settled[0] < early[0] < early[2] < settled[2]
    assert 0 < settled[0] and settled[2] < 360
    assert 640*.5 < settled[1] < settled[3] < 640*.63

    phrase = block("in the")
    assert blue_bounds(frame(.5)) is None
    phrase['words'][0]['is_highlight'] = True
    assert blue_bounds(frame(.5))


def test_echo_cues_each_word_without_moving_previous_words():
    style = dict(animation="echo", font_family="Inter", keyword_font="Bebas Neue",
                 keyword_scale=2.05, font_size=95, position_y=74,
                 active_color="#76f6ff", text_color="#ffffff")
    phrase = block("Feel the rhythm")

    def frame(t):
        return render_caption_image(phrase, 0, style, 540, 960, frame_time=t)

    def changed(a, b):
        return ImageChops.difference(a, b).getbbox(alpha_only=False)

    first = frame(.3)
    second = frame(.65)
    assert first.getbbox()[2] < second.getbbox()[2]
    assert second.getbbox()[2] > 270
    assert not changed(first, frame(.34))
    assert changed(first, second)[0] > first.getbbox()[2]
    assert changed(second, frame(.98))[1] > second.getbbox()[3]
    for start in (0, .35, .7):
        assert changed(frame(start+.03), frame(start+.27))

    # Words following a manually emphasized keyword also wait for their cues.
    phrase["words"][1]["is_highlight"] = True
    assert changed(frame(.68), frame(.76))
    assert changed(frame(.76), frame(.98))


@pytest.mark.parametrize("mode,base,accent,scale", [
    ("slam", "Open Sauce Sans", "Peace Sans", 2.03),
    ("drift", "Inter", "Tempting", 2.0),
    ("slam", "Recoleta", "Berthold", 1.62),
    ("drift", "Proxima Nova Condensed", "Sailors", 2.16),
    ("slam", "Avant Garde Gothic", "Cooper BT", 1.97),
    ("drift", "Citadel Script", "Helvetica Now", .96),
])
def test_poster_pairs_have_safe_margins_and_spoken_word_reveals(mode, base, accent, scale):
    style = dict(animation=mode, poster=True, font_family=base, keyword_font=accent,
                 keyword_scale=scale, font_size=150, position_y=85,
                 active_color="#ffffff", text_color="#ffffff", glow_percent=0)
    phrase = block("Kal phir automatically")
    def frame(t):
        return render_caption_image(phrase, 2, style, 360, 640, frame_time=t)

    assert frame(-.001).getbbox() is None
    assert frame(.25).getbbox()
    assert ImageChops.difference(frame(.69), frame(.98)).getbbox(alpha_only=False)
    for t in (.76, .98, 1.2):
        left, top, right, bottom = frame(t).getbbox()
        assert 0 < left < right < 360
        assert 0 < top < bottom < 640
