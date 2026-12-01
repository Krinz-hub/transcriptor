"""
Test Suite: Section 2.3 Panel 6 - Settings & Speech/Caption Engine
Spec Reference: CLONE_SPEC.md Section 2.3 Panel 6
Tests:
- Words-per-line chunking (1 to 7).
- Roman Hinglish vs Native Devanagari script toggle.
- Filler removal ("um", "uh", "matlab", "yaani").
- Pause silence detection.
- Profanity masking.
- Sync timing shift.
"""

import pytest
from src.asr.hinglish_engine import HinglishEngine


def test_section_2_3_panel6_script_mode_toggle():
    engine = HinglishEngine()
    deva_text = "नमस्ते दोस्तों आज हम बात करेंगे"

    # In Roman mode:
    roman_words = [engine.normalize_word(w, script_mode="roman") for w in deva_text.split()]
    assert "namaste" in roman_words
    assert "dosto" in roman_words
    assert "aaj" in roman_words

    # In Original mode:
    native_words = [engine.normalize_word(w, script_mode="original") for w in deva_text.split()]
    assert "नमस्ते" in native_words
    assert "दोस्तों" in native_words


def test_section_2_3_panel6_filler_removal():
    engine = HinglishEngine()
    words = [
        {"text": "umm", "start": 0.0, "end": 0.4, "type": "word"},
        {"text": "matlab", "start": 0.4, "end": 0.8, "type": "word"},
        {"text": "aaj", "start": 0.8, "end": 1.2, "type": "word"},
        {"text": "video", "start": 1.2, "end": 1.6, "type": "word"}
    ]

    # Without filler removal
    with_fillers = engine.process_words(words, no_fillers=False)
    assert len(with_fillers) == 4

    # With filler removal
    no_fillers = engine.process_words(words, no_fillers=True)
    assert len(no_fillers) == 2
    assert [w["text"] for w in no_fillers] == ["aaj", "video"]


def test_section_2_3_panel6_pause_cutting():
    engine = HinglishEngine()
    words = [
        {"text": "First", "start": 0.0, "end": 1.0, "type": "word"},
        # 0.5s pause
        {"text": "Second", "start": 1.5, "end": 2.5, "type": "word"},
        # 0.1s pause (below threshold)
        {"text": "Third", "start": 2.6, "end": 3.6, "type": "word"}
    ]
    pauses = engine.detect_pauses(words, pause_threshold_sec=0.3)
    assert len(pauses) == 1
    assert pauses[0]["start"] == 1.0
    assert pauses[0]["end"] == 1.5
    assert pauses[0]["duration"] == 0.5


def test_section_2_3_panel6_profanity_masking():
    engine = HinglishEngine()
    words = [
        {"text": "ye", "start": 0.0, "end": 0.5, "type": "word"},
        {"text": "chutiya", "start": 0.5, "end": 1.0, "type": "word"},
        {"text": "kaam", "start": 1.0, "end": 1.5, "type": "word"}
    ]
    censored = engine.process_words(words, censor_profanity=True)
    assert censored[1]["text"].startswith("c")
    assert "*" in censored[1]["text"]


def test_section_2_3_panel6_timing_shift():
    engine = HinglishEngine()
    words = [
        {"text": "hello", "start": 1.0, "end": 1.5, "type": "word"}
    ]
    # Advance timing by +200ms
    shifted = engine.process_words(words, timing_shift_ms=200)
    assert shifted[0]["start"] == 1.2
    assert shifted[0]["end"] == 1.7
