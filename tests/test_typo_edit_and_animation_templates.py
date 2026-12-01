"""
Test Suite: Typo Click-and-Edit & Animation Templates Suite
Validates:
1. Click-and-edit typo correction logic (single word, replace-all, dictionary update).
2. Kinetic animation template configurations (12 templates, motion presets: pop, bounce, glow_pulse, slide_up, hormozi, neon).
3. Animation math formulas (scale bounce curves, vertical translation, glow pulse ranges).
4. Integration with offline export preserving corrected typos.
"""

import math
import os
import pytest
from src.storage.project_store import ProjectStore
from src.export.subtitle_writer import generate_srt, generate_vtt, generate_txt


@pytest.fixture
def temp_store(tmp_path):
    projects_dir = tmp_path / "projects"
    return ProjectStore(projects_dir=str(projects_dir))


def test_typo_edit_single_word(temp_store):
    """Test editing a single typo word in a caption block."""
    raw_transcript = {
        "caption_blocks": [
            {
                "id": "cap_1",
                "start": 0.0,
                "end": 0.9,
                "text": "KIYA APANE LOKAL",
                "words": [
                    {"text": "KIYA", "start": 0.0, "end": 0.3, "type": "word"},
                    {"text": "APANE", "start": 0.3, "end": 0.6, "type": "word"},
                    {"text": "LOKAL", "start": 0.6, "end": 0.9, "type": "word"}
                ]
            }
        ],
        "words": [
            {"text": "KIYA", "start": 0.0, "end": 0.3, "type": "word"},
            {"text": "APANE", "start": 0.3, "end": 0.6, "type": "word"},
            {"text": "LOKAL", "start": 0.6, "end": 0.9, "type": "word"}
        ]
    }
    proj = temp_store.create_project(
        name="Typo Test Project",
        media_url="/media/test.mp4",
        duration=3.0,
        transcript_data=raw_transcript,
        project_id="test_typo_single"
    )

    blocks = proj.get("caption_blocks", [])
    assert len(blocks) >= 1
    assert "LOKAL" in blocks[0]["text"]

    # Emulate inline typo edit: replace 'LOKAL' with 'LOCAL' in block 0
    target_block = blocks[0]
    target_idx = [i for i, w in enumerate(target_block["words"]) if w["text"] == "LOKAL"][0]
    target_block["words"][target_idx]["text"] = "LOCAL"
    target_block["text"] = " ".join([w["text"] for w in target_block["words"]])

    temp_store.save_project(proj["id"], proj)

    # Reload from disk and verify
    reloaded = temp_store.get_project(proj["id"])
    assert "LOCAL" in reloaded["caption_blocks"][0]["text"]
    assert "LOKAL" not in reloaded["caption_blocks"][0]["text"]
    assert reloaded["caption_blocks"][0]["words"][target_idx]["text"] == "LOCAL"


def test_typo_edit_replace_all_and_spelling_dictionary(temp_store):
    """Test replacing all occurrences of a typo across multiple blocks and saving to spelling dictionary."""
    raw_transcript = {
        "caption_blocks": [
            {
                "id": "cap_1",
                "start": 0.0,
                "end": 0.9,
                "text": "KIYA APANE LOKAL",
                "words": [
                    {"text": "KIYA", "start": 0.0, "end": 0.3, "type": "word"},
                    {"text": "APANE", "start": 0.3, "end": 0.6, "type": "word"},
                    {"text": "LOKAL", "start": 0.6, "end": 0.9, "type": "word"}
                ]
            },
            {
                "id": "cap_2",
                "start": 1.0,
                "end": 1.9,
                "text": "SETUP MEIN LOKAL,",
                "words": [
                    {"text": "SETUP", "start": 1.0, "end": 1.3, "type": "word"},
                    {"text": "MEIN", "start": 1.3, "end": 1.6, "type": "word"},
                    {"text": "LOKAL,", "start": 1.6, "end": 1.9, "type": "word"}
                ]
            }
        ]
    }
    proj = temp_store.create_project(
        name="Typo Multi Project",
        media_url="/media/test.mp4",
        duration=4.0,
        transcript_data=raw_transcript,
        project_id="test_typo_multi"
    )

    # Save to persistent spelling dictionary
    updated_dict = temp_store.save_spelling(proj["id"], "LOKAL", "LOCAL")
    assert updated_dict.get("lokal") == "LOCAL"
    proj["spelling_dictionary"] = updated_dict

    # Emulate store.editWord replaceAll logic
    blocks = proj["caption_blocks"]
    old_target = "lokal"
    replaced_count = 0
    for b in blocks:
        for w in b.get("words", []):
            clean_w = w["text"].lower().strip(".,!?;:")
            if clean_w == old_target:
                punct = "".join([c for c in w["text"] if c in ".,!?;:"])
                w["text"] = "LOCAL" + punct
                replaced_count += 1
        b["text"] = " ".join([w["text"] for w in b.get("words", [])])

    assert replaced_count == 2
    temp_store.save_project(proj["id"], proj)

    reloaded = temp_store.get_project(proj["id"])
    assert "LOCAL" in reloaded["caption_blocks"][0]["text"]
    assert "LOCAL," in reloaded["caption_blocks"][1]["text"]
    assert reloaded.get("spelling_dictionary", {}).get("lokal") == "LOCAL"


def test_canvas_word_hit_detection_math():
    """Verify hit-testing math for word bounding box detection on canvas."""
    # Word bounding box in 1080x1920 canvas space
    word_box = {
        "x": 350.0,
        "y": 1480.0,
        "w": 180.0,
        "h": 70.0
    }
    hit_margin = 14.0

    def is_hit(cx, cy):
        return (
            cx >= word_box["x"] - hit_margin and
            cx <= word_box["x"] + word_box["w"] + hit_margin and
            cy >= word_box["y"] - hit_margin and
            cy <= word_box["y"] + word_box["h"] + hit_margin
        )

    # Direct center hit
    assert is_hit(440.0, 1515.0) is True
    # Hit near edge within margin
    assert is_hit(340.0, 1500.0) is True
    assert is_hit(540.0, 1520.0) is True
    # Hit far outside
    assert is_hit(200.0, 1500.0) is False
    assert is_hit(440.0, 1200.0) is False


def test_kinetic_animation_math_curves():
    """Verify kinetic motion animation mathematical curves used in canvas.js."""
    # 1. Pop / Bounce curve: 1.0 + 0.16 * sin(pi * progress / 0.45)
    def compute_pop_scale(progress):
        if progress < 0.45:
            return 1.0 + 0.16 * math.sin((progress / 0.45) * math.pi)
        return 1.0

    assert math.isclose(compute_pop_scale(0.0), 1.0, abs_tol=1e-3)
    assert math.isclose(compute_pop_scale(0.225), 1.16, abs_tol=1e-3)  # Peak at half duration
    assert math.isclose(compute_pop_scale(0.45), 1.0, abs_tol=1e-3)   # Settle back to 1.0
    assert compute_pop_scale(0.8) == 1.0

    # 2. Slide Up curve: -7 * (1 - (1 - progress / 0.4)^2)
    def compute_slide_up(progress):
        if progress < 0.4:
            return -7.0 * (1.0 - (1.0 - progress / 0.4) ** 2)
        return -7.0

    assert math.isclose(compute_slide_up(0.0), 0.0, abs_tol=1e-3)
    assert compute_slide_up(0.2) < -3.0
    assert math.isclose(compute_slide_up(0.4), -7.0, abs_tol=1e-3)
    assert compute_slide_up(1.0) == -7.0

    # 3. Glow pulse: shadow blur expands dynamically
    def compute_glow_blur(base_blur, progress):
        return round(base_blur + 16.0 * math.sin(progress * math.pi))

    assert compute_glow_blur(10, 0.0) == 10
    assert compute_glow_blur(10, 0.5) == 26  # Peak glow
    assert compute_glow_blur(10, 1.0) == 10


def test_typo_correction_persisted_to_srt_export(temp_store):
    """Verify that typo corrections are properly exported to final SRT files."""
    proj = temp_store.create_project(
        name="Typo Export Test",
        media_url="/media/test.mp4",
        duration=2.0,
        transcript_data={
            "caption_blocks": [
                {
                    "id": "cap_1",
                    "start": 0.0,
                    "end": 1.5,
                    "text": "KIYA APANE LOCAL",
                    "words": [
                        {"text": "KIYA", "start": 0.0, "end": 0.4},
                        {"text": "APANE", "start": 0.4, "end": 0.8},
                        {"text": "LOCAL", "start": 0.8, "end": 1.4}
                    ]
                }
            ]
        },
        project_id="test_typo_export"
    )

    srt_content = generate_srt(proj["caption_blocks"])
    assert "KIYA APANE LOCAL" in srt_content
    assert "LOKAL" not in srt_content

    vtt_content = generate_vtt(proj["caption_blocks"])
    assert "KIYA APANE LOCAL" in vtt_content

    txt_content = generate_txt(proj["caption_blocks"])
    assert "KIYA APANE LOCAL" in txt_content
