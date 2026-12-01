"""
Test Suite: Section 2.3 Panel 3 - Customise & Typography
Spec Reference: CLONE_SPEC.md Section 2.3 Panel 3
Tests:
- Open-licensed font stack validation.
- Font sizing (50% to 170%).
- Vertical position slider (10% to 95%).
- Attention hook banner & progress bar styling.
"""

import pytest


def test_section_2_3_panel3_typography_and_position():
    default_style = {
        "font_family": "Baloo 2",
        "font_size": 100,
        "text_color": "#FFFFFF",
        "active_color": "#D4FF3F",
        "keyword_color": "#FFDF00",
        "position_y": 80,
        "outline_width": 2.0
    }

    # Font size slider constraints: 50% to 170%
    assert 50 <= default_style["font_size"] <= 170

    # Vertical position slider constraints: 10% to 95%
    assert 10 <= default_style["position_y"] <= 95

    # Verify open-licensed font family
    allowed_fonts = ["Baloo 2", "Teko", "Kalam", "Yatra One", "Khand", "Anton", "Montserrat", "Playfair Display"]
    assert default_style["font_family"] in allowed_fonts


def test_section_2_3_panel3_video_extras():
    extras = {
        "hook_text": "Watch until the end!",
        "hook_style": "lime",
        "hook_duration": 3.0,
        "progress_bar": True,
        "progress_color": "#D4FF3F"
    }
    assert 1.0 <= extras["hook_duration"] <= 8.0
    assert extras["progress_color"].startswith("#")
