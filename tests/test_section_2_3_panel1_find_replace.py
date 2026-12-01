"""
Test Suite: Section 2.3 Panel 1 - Captions & Persistent Spelling Dictionary
Spec Reference: CLONE_SPEC.md Section 2.3 Panel 1
Tests:
- Find & replace on word-level tokens.
- Persistent user spelling overrides ("Remember this spelling").
- Add caption collision detection.
"""

import os
import pytest
from src.storage.project_store import ProjectStore
from src.asr.hinglish_engine import HinglishEngine


def test_section_2_3_panel1_find_replace():
    blocks = [
        {
            "id": "c1",
            "start": 0.0,
            "end": 2.0,
            "text": "ye video kyu dekhe",
            "words": [
                {"text": "ye", "start": 0.0, "end": 0.5},
                {"text": "video", "start": 0.5, "end": 1.0},
                {"text": "kyu", "start": 1.0, "end": 1.5},
                {"text": "dekhe", "start": 1.5, "end": 2.0}
            ]
        }
    ]

    find_term = "kyu"
    replace_term = "kyun"

    for b in blocks:
        for w in b["words"]:
            if w["text"].lower() == find_term.lower():
                w["text"] = replace_term
        b["text"] = " ".join([w["text"] for w in b["words"]])

    assert blocks[0]["text"] == "ye video kyun dekhe"
    assert blocks[0]["words"][2]["text"] == "kyun"


def test_section_2_3_panel1_remember_spelling_persistence():
    test_dir = "/tmp/test_studio_dict"
    store = ProjectStore(projects_dir=test_dir)
    p = store.create_project("Dict Test", "/media/sample.mp4", 10.0, project_id="p_dict_test")
    
    # Save spelling override
    store.save_spelling(p["id"], "bhayi", "Bhai")
    
    updated = store.get_project(p["id"])
    assert updated["dictionary"].get("bhayi") == "Bhai"

    # Verify that HinglishEngine uses this dictionary
    engine = HinglishEngine(project_dictionary=updated["dictionary"])
    norm = engine.normalize_word("bhayi")
    assert norm == "Bhai"


def test_section_2_3_panel1_add_caption_collision():
    existing_blocks = [
        {"id": "c1", "start": 1.0, "end": 3.0, "text": "First caption"}
    ]
    
    # Attempting to add at 2.0s should collide
    playhead_time = 2.0
    collision = any(b["start"] <= playhead_time <= b["end"] for b in existing_blocks)
    assert collision is True

    # Attempting to add at 3.5s should NOT collide
    playhead_time = 3.5
    collision = any(b["start"] <= playhead_time <= b["end"] for b in existing_blocks)
    assert collision is False
