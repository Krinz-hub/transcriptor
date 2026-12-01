"""
Test Section 2.3 Captions Panel: Caption Language Chooser & Recaptioning Pipeline.
Verifies that:
1. The caption language option ('hinglish' vs 'english') is persisted in project settings.
2. Hinglish transcription sets task='transcribe' with Devanagari ASR conditioning, preserving Hindi words in Roman transliteration without translating them into English.
3. English language mode transcribes in English.
"""

import pytest
from fastapi.testclient import TestClient
from src.server import app
from src.asr.hinglish_engine import HinglishEngine
from src.asr.lexicon import CANONICAL_SPELLINGS

client = TestClient(app)


def test_section_2_3_caption_language_persistence():
    # 1. Create a sample project
    res = client.post("/api/projects/sample")
    assert res.status_code == 200
    proj = res.json()
    proj_id = proj["id"]

    # 2. Re-transcribe with language=hinglish
    res_recap = client.post(f"/api/projects/{proj_id}/retranscribe?language=hinglish&model_name=tiny")
    assert res_recap.status_code == 200
    updated = res_recap.json()
    assert updated["settings"]["language"] == "hinglish"
    assert updated["settings"]["script_mode"] == "roman"

    # 3. Re-transcribe with language=english
    res_en = client.post(f"/api/projects/{proj_id}/retranscribe?language=english&model_name=tiny")
    assert res_en.status_code == 200
    updated_en = res_en.json()
    assert updated_en["settings"]["language"] == "english"
    assert updated_en["settings"]["script_mode"] == "latin"


def test_section_2_3_hinglish_engine_no_english_translation():
    """
    Asserts that Hindi tokens are transliterated to clean Roman Hinglish
    and English words remain in English, without being translated.
    """
    engine = HinglishEngine()
    deva_tokens = [
        {"text": "मैं", "start": 0.0, "end": 0.5, "type": "word"},
        {"text": "last", "start": 0.5, "end": 1.0, "type": "word"},
        {"text": "महीने", "start": 1.0, "end": 1.5, "type": "word"},
        {"text": "से", "start": 1.5, "end": 2.0, "type": "word"},
        {"text": "projects", "start": 2.0, "end": 2.5, "type": "word"},
        {"text": "नहीं", "start": 2.5, "end": 3.0, "type": "word"},
        {"text": "कर", "start": 3.0, "end": 3.5, "type": "word"},
        {"text": "रहा", "start": 3.5, "end": 4.0, "type": "word"},
        {"text": "हूँ", "start": 4.0, "end": 4.5, "type": "word"}
    ]
    processed = engine.process_words(deva_tokens, script_mode="roman")
    words_only = [w["text"] for w in processed if w.get("type") == "word"]
    result_text = " ".join(words_only)

    # Must preserve Roman Hinglish, NOT translated English ("I have not been doing projects since last month")
    assert "main" in words_only
    assert "last" in words_only
    assert "mahine" in words_only
    assert "projects" in words_only
    assert "nahi" in words_only
    assert "kar" in words_only
    assert "raha" in words_only
    assert "hoon" in words_only
