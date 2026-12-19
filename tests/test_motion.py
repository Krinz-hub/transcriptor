"""Animation overrides target the font, not a caption index or one phrase."""

import pytest
from fastapi import HTTPException
from PIL import ImageChops

from src import hosted
from src.export.motion import EFFECTS, word_motion
from src.export.renderer import render_caption_image


def render(style, t, offset=0):
    block = dict(
        start=offset,
        end=offset + 1,
        words=[
            dict(text="Feel", type="word", start=offset, end=offset + 0.5),
            dict(text="alive", type="word", start=offset + 0.5, end=offset + 1, is_highlight=True),
        ],
    )
    base = dict(
        font_family="Inter",
        text_color="#ffffff",
        active_color="#ff7942",
        position_y=60,
        font_size=110,
        glow_percent=85,
        outline_width=0,
        animation="pop",
    )
    return render_caption_image(
        block, int(t >= 0.5), {**base, **style}, 360, 640, frame_time=t + offset
    )


@pytest.mark.parametrize("effect", sorted(EFFECTS))
def test_animation_timing(effect):
    style = dict(word_motion=effect)
    assert not render(style, -0.01).getbbox()
    assert render(style, 0.04).getbbox()
    start = render(style, 0.54)
    end = render(style, 1.0)
    assert ImageChops.difference(start, end).getbbox(alpha_only=False), effect
    assert start.tobytes() == render(style, 0.54, 4).tobytes()


@pytest.mark.parametrize(
    "mode,body,accent",
    [
        ("studio_glow", "Inter Tight Medium", "Inter Tight ExtraBold"),
        ("echo", "Inter", "Bebas Neue"),
        ("drift", "Citadel Script", "Helvetica Now"),
    ],
)
def test_font_override_only_changes_target(mode, body, accent):
    style = dict(
        font_family=body,
        keyword_font=accent,
        keyword_scale=1.5,
        animation=mode,
        word_motion="off",
        poster=mode == "drift",
        skip_words="",
    )
    override = dict(style, font_motions={accent: "typewriter"})
    assert word_motion(override, body) == "off"
    assert word_motion(override, accent) == "typewriter"
    assert render(override, 0.04).tobytes() == render(style, 0.04).tobytes()
    for offset in [0, 4]:
        assert render(override, 0.55, offset).tobytes() != render(style, 0.55, offset).tobytes()
    assert render(override, 0.96).tobytes() == render(style, 0.96).tobytes()
    override["font_motions"][body] = "preset"
    assert word_motion(override, body) is None


def test_hosted_motion_validation(monkeypatch):
    monkeypatch.setattr(hosted, "HOSTED", True)
    hosted.validate_update(
        {"style": {"word_motion": "off", "font_motions": {"Cooper BT": "bounce"}}}, 2
    )
    for invalid in (
        {"font_motions": {"Inter": {}}},
        {"word_motion": "unknown"},
        {"font_motions": ["left"]},
    ):
        with pytest.raises(HTTPException):
            hosted.validate_update({"style": invalid}, 2)
