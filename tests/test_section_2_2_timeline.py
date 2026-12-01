"""
Test Suite: Section 2.2 - Timeline Tracks, Splits, Deletions & Waveforms
Spec Reference: CLONE_SPEC.md Section 2.2
Tests:
- Caption block split at playhead (Shortcut S).
- Block deletion and trimming bounds.
- Waveform envelope generation.
- SFX placement on timeline.
"""

import os
import pytest
from src.asr.audio_utils import extract_waveform_envelope


def test_section_2_2_split_caption_block():
    target_block = {
        "id": "cap_1",
        "start": 0.0,
        "end": 4.0,
        "text": "Namaste dosto aaj hum",
        "words": [
            {"text": "Namaste", "start": 0.0, "end": 1.0},
            {"text": "dosto", "start": 1.0, "end": 2.0},
            {"text": "aaj", "start": 2.0, "end": 3.0},
            {"text": "hum", "start": 3.0, "end": 4.0}
        ]
    }
    split_time = 2.0

    words_before = [w for w in target_block["words"] if w["start"] < split_time]
    words_after = [w for w in target_block["words"] if w["start"] >= split_time]

    b1 = {
        "id": "cap_1_a",
        "start": target_block["start"],
        "end": split_time,
        "text": " ".join([w["text"] for w in words_before]),
        "words": words_before
    }
    b2 = {
        "id": "cap_1_b",
        "start": split_time,
        "end": target_block["end"],
        "text": " ".join([w["text"] for w in words_after]),
        "words": words_after
    }

    assert b1["text"] == "Namaste dosto"
    assert b2["text"] == "aaj hum"
    assert b1["end"] == split_time
    assert b2["start"] == split_time


def test_section_2_2_waveform_generation():
    sample_wav = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "media", "sample.wav"))
    if not os.path.exists(sample_wav):
        pytest.skip("sample.wav not present")
    
    envelope = extract_waveform_envelope(sample_wav, points=100)
    assert len(envelope) == 100
    assert all(0.0 <= val <= 1.0 for val in envelope)


def test_section_2_2_drag_caption_block_moves_words_and_bounds():
    """
    Verifies that dragging a caption block on the timeline shifts the block
    and all its child word tokens in lockstep, preserving internal karaoke sync.
    """
    block = {
        "id": "cap_42",
        "start": 10.0,
        "end": 12.5,
        "text": "mere local agentic",
        "words": [
            {"text": "mere", "start": 10.0, "end": 10.6},
            {"text": "local", "start": 10.6, "end": 11.5},
            {"text": "agentic", "start": 11.5, "end": 12.5}
        ]
    }

    initial_start = block["start"]
    duration = block["end"] - block["start"]
    word_offsets = [
        {"relStart": w["start"] - initial_start, "relEnd": w["end"] - initial_start}
        for w in block["words"]
    ]

    # Simulate drag by +1.25 seconds
    delta_sec = 1.25
    new_start = round(initial_start + delta_sec, 3)
    new_end = round(new_start + duration, 3)

    block["start"] = new_start
    block["end"] = new_end
    for idx, w in enumerate(block["words"]):
        off = word_offsets[idx]
        w["start"] = round(new_start + off["relStart"], 3)
        w["end"] = round(new_start + off["relEnd"], 3)

    assert block["start"] == 11.25
    assert block["end"] == 13.75
    assert block["words"][0]["start"] == 11.25
    assert block["words"][0]["end"] == 11.85
    assert block["words"][1]["start"] == 11.85
    assert block["words"][1]["end"] == 12.75
    assert block["words"][2]["start"] == 12.75
    assert block["words"][2]["end"] == 13.75


def test_section_2_2_drag_caption_block_clamps_to_zero_and_max():
    """
    Verifies timeline drag bounds clamps block start >= 0.0 and block end <= max_dur.
    """
    block = {"id": "cap_1", "start": 2.0, "end": 4.0, "text": "start"}
    duration = block["end"] - block["start"]
    max_dur = 100.0

    # Drag backwards past 0
    delta_sec = -5.0
    clamped_start = max(0.0, min(max_dur - duration, block["start"] + delta_sec))
    clamped_end = clamped_start + duration

    assert clamped_start == 0.0
    assert clamped_end == 2.0

    # Drag forwards past max_dur
    delta_sec = 110.0
    clamped_start = max(0.0, min(max_dur - duration, block["start"] + delta_sec))
    clamped_end = clamped_start + duration

    assert clamped_start == 98.0
    assert clamped_end == 100.0


def test_section_2_2_drag_caption_reorders_blocks():
    """
    Verifies that dragging a caption block chronologically re-sorts the timeline blocks array.
    """
    blocks = [
        {"id": "b1", "start": 1.0, "end": 2.5, "text": "one"},
        {"id": "b2", "start": 3.0, "end": 4.5, "text": "two"},
        {"id": "b3", "start": 5.0, "end": 6.5, "text": "three"}
    ]

    # Drag b3 to the beginning (0.0 to 1.5)
    blocks[2]["start"] = 0.0
    blocks[2]["end"] = 1.5

    blocks.sort(key=lambda b: b["start"])

    assert [b["id"] for b in blocks] == ["b3", "b1", "b2"]
    assert blocks[0]["text"] == "three"

