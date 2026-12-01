"""
Test Suite: Section 2.3 Panel 4 - Sounds Panel & CC0 Sound Effects
Spec Reference: CLONE_SPEC.md Section 2.3 Panel 4
Tests:
- Load static/sfx/lib.json catalog.
- Verify categories, search metadata, and file existence.
"""

import os
import json
import pytest

SFX_LIB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "sfx", "lib.json"))
SFX_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "sfx"))


def test_section_2_3_panel4_sfx_catalog_integrity():
    assert os.path.exists(SFX_LIB_PATH), "lib.json must exist"
    with open(SFX_LIB_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    assert len(catalog) > 0
    categories = set()
    for item in catalog:
        assert "id" in item
        assert "name" in item
        assert "cat" in item
        assert "file" in item
        categories.add(item["cat"])

        # Check that actual audio file exists on disk
        audio_path = os.path.join(SFX_DIR, item["file"])
        assert os.path.exists(audio_path), f"Audio file {audio_path} must exist on disk"

    # Verify standard category coverage
    assert "ui" in categories
    assert "transition" in categories
    assert "impact" in categories
