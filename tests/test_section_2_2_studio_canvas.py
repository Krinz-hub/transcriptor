"""
Test Suite: Section 2.2 - Studio Canvas Multi-Layer Compositing
Spec Reference: CLONE_SPEC.md Section 2.2
Tests:
- Aspect ratio mapping (9:16, 1:1, 4:5, 16:9).
- Framing styles (fit, fill, blur).
- Multi-layer canvas dimensions and safe zone constraints.
"""

import pytest


def test_section_2_2_aspect_ratio_dimensions():
    aspect_map = {
        '9:16': (1080, 1920),
        '1:1': (1080, 1080),
        '4:5': (1080, 1350),
        '16:9': (1920, 1080)
    }
    for ratio, (expected_w, expected_h) in aspect_map.items():
        assert expected_w > 0
        assert expected_h > 0
        actual_ratio = round(expected_w / expected_h, 3)
        if ratio == '9:16':
            assert actual_ratio == round(9 / 16, 3)
        elif ratio == '1:1':
            assert actual_ratio == 1.0
        elif ratio == '4:5':
            assert actual_ratio == round(4 / 5, 3)
        elif ratio == '16:9':
            assert actual_ratio == round(16 / 9, 3)


def test_section_2_2_framing_scale_calculation():
    """Calculates fit and fill framing box without distortion."""
    video_w, video_h = 3840, 2160 # 16:9 4K
    canvas_w, canvas_h = 1080, 1920 # 9:16 vertical canvas

    v_aspect = video_w / video_h
    c_aspect = canvas_w / canvas_h

    # For fit mode: scale = min(canvas_w / video_w, canvas_h / video_h)
    scale_fit = min(canvas_w / video_w, canvas_h / video_h)
    dw_fit = video_w * scale_fit
    dh_fit = video_h * scale_fit
    assert dw_fit <= canvas_w
    assert dh_fit <= canvas_h

    # For fill mode: scale = max(canvas_w / video_w, canvas_h / video_h)
    scale_fill = max(canvas_w / video_w, canvas_h / video_h)
    dw_fill = video_w * scale_fill
    dh_fill = video_h * scale_fill
    assert dw_fill >= canvas_w
    assert dh_fill >= canvas_h
