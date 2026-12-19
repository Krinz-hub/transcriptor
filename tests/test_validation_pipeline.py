"""
Test Suite: Multi-Stage Transcription Validation & Small Model AI Verification
Validates:
1. Stage 1: Repetition & Acoustic Hallucination Filter (collapsing stutter/echo loops).
2. Stage 2: Lexicon & Phonetic Normalizer (lokal->local, spa.d->speed, ejana tek->agentic, alolam->LLM).
3. Stage 3: Small Model Contextual Validator (0.5B lightweight AI for spellings and sentence understanding).
4. Stage 4: Sentence Understanding & Capitalization/Punctuation Normalizer.
5. Stage 5: Word-Level Timestamp & Invariant Verifier (monotonicity & audio synchronization).
6. Server Endpoint: POST /api/projects/{id}/validate.
"""

import pytest
from fastapi.testclient import TestClient
from src.server import app, store
from src.asr.validator import MultiStageValidator, ValidationReport, get_small_validator_model


@pytest.fixture
def client():
    return TestClient(app)


def test_stage_1_repetition_and_artifact_filter():
    """Verify that stuttering/repeated words and ghost tokens are properly collapsed."""
    raw_words = [
        {"text": "So", "start": 0.0, "end": 0.2, "type": "word"},
        {"text": " ", "start": 0.2, "end": 0.22, "type": "spacing"},
        {"text": "hai", "start": 0.22, "end": 0.35, "type": "word"},
        {"text": " ", "start": 0.35, "end": 0.37, "type": "spacing"},
        {"text": "hai", "start": 0.37, "end": 0.50, "type": "word"},  # Duplicate
        {"text": " ", "start": 0.50, "end": 0.52, "type": "spacing"},
        {"text": "projects", "start": 0.52, "end": 0.90, "type": "word"}
    ]

    validator = MultiStageValidator(use_small_model=False)
    cleaned, reps = validator._stage_1_repetition_filter(raw_words)

    word_texts = [w["text"] for w in cleaned if w.get("type") == "word"]
    assert reps >= 1
    assert word_texts == ["So", "hai", "projects"]
    # Check start and end timing collapsed properly
    hai_token = [w for w in cleaned if w.get("text") == "hai"][0]
    assert hai_token["start"] == 0.22
    assert hai_token["end"] == 0.50


def test_stage_2_lexicon_and_phonetics():
    """Verify phonetic corrections for common creator/tech mishearings."""
    raw_words = [
        {"text": "kiya", "start": 0.0, "end": 0.3, "type": "word"},
        {"text": "apane", "start": 0.3, "end": 0.6, "type": "word"},
        {"text": "lokal", "start": 0.6, "end": 0.9, "type": "word"},
        {"text": "setup", "start": 0.9, "end": 1.2, "type": "word"},
        {"text": "mein", "start": 1.2, "end": 1.5, "type": "word"},
        {"text": "alolam", "start": 1.5, "end": 1.8, "type": "word"},
        {"text": "spa.d", "start": 1.8, "end": 2.1, "type": "word"},
        {"text": "check", "start": 2.1, "end": 2.4, "type": "word"},
        {"text": "kiya", "start": 2.4, "end": 2.7, "type": "word"}
    ]

    validator = MultiStageValidator(
        user_dictionary={"check": "verify"},
        use_small_model=False
    )
    validated, fixes = validator._stage_2_lexicon_normalizer(raw_words, script_mode="roman")

    word_texts = [w["text"] for w in validated if w.get("type") == "word"]
    assert "local" in word_texts
    assert "apne" in word_texts
    assert "LLM" in word_texts
    assert "speed" in word_texts
    assert "verify" in word_texts  # User dictionary applied
    assert len(fixes) >= 4


def test_stage_2_phrase_validation():
    """Verify multi-word phrase patterns like 'ejana tek' -> 'agentic tech'."""
    raw_words = [
        {"text": "hum", "start": 0.0, "end": 0.3, "type": "word"},
        {"text": "ejana", "start": 0.3, "end": 0.6, "type": "word"},
        {"text": "tek", "start": 0.6, "end": 0.9, "type": "word"},
        {"text": "vaale", "start": 0.9, "end": 1.2, "type": "word"},
        {"text": "projects", "start": 1.2, "end": 1.5, "type": "word"}
    ]

    validator = MultiStageValidator(use_small_model=False)
    validated, fixes = validator._stage_2_lexicon_normalizer(raw_words, script_mode="roman")

    word_texts = [w["text"] for w in validated if w.get("type") == "word"]
    assert "agentic" in word_texts
    assert "tech" in word_texts
    assert "wale" in word_texts


def test_stage_3_small_model_availability_and_inference():
    """Verify that small model (0.5B, <500MB RAM) loads and runs sentence understanding."""
    pytest.importorskip("transformers", reason="Optional validator requires requirements-validator.txt")
    tokenizer, model = get_small_validator_model()
    assert tokenizer is not None, "Small 0.5B tokenizer must be available"
    assert model is not None, "Small 0.5B model must be available"

    raw_words = [
        {"text": "kiya", "start": 0.0, "end": 0.3, "type": "word"},
        {"text": "apane", "start": 0.3, "end": 0.6, "type": "word"},
        {"text": "lokal", "start": 0.6, "end": 0.9, "type": "word"},
        {"text": "LLM", "start": 0.9, "end": 1.2, "type": "word"},
        {"text": "run", "start": 1.2, "end": 1.5, "type": "word"}
    ]

    validator = MultiStageValidator(use_small_model=True)
    validated, fixes = validator._stage_3_small_model_validator(raw_words)

    # Word count and timestamps must remain strictly intact
    assert len(validated) == 5
    for i, w in enumerate(validated):
        assert w["start"] == raw_words[i]["start"]
        assert w["end"] == raw_words[i]["end"]


def test_stage_4_casing_and_proper_nouns():
    """Verify sentence start capitalization and acronym uppercase."""
    raw_words = [
        {"text": "so", "start": 0.0, "end": 0.3, "type": "word"},
        {"text": "hi", "start": 0.3, "end": 0.6, "type": "word"},
        {"text": "guys.", "start": 0.6, "end": 0.9, "type": "word"},
        {"text": "maine", "start": 0.9, "end": 1.2, "type": "word"},
        {"text": "qwen", "start": 1.2, "end": 1.5, "type": "word"},
        {"text": "aur", "start": 1.5, "end": 1.8, "type": "word"},
        {"text": "llm", "start": 1.8, "end": 2.1, "type": "word"},
        {"text": "run", "start": 2.1, "end": 2.4, "type": "word"},
        {"text": "kiya.", "start": 2.4, "end": 2.7, "type": "word"}
    ]

    validator = MultiStageValidator(use_small_model=False)
    cased, count = validator._stage_4_casing_and_sentence_structure(raw_words)

    texts = [w["text"] for w in cased]
    assert texts[0] == "So"         # First sentence capital
    assert texts[3] == "Maine"      # Second sentence capital
    assert texts[4] == "Qwen"       # Proper noun
    assert texts[6] == "LLM"        # Tech acronym
    assert count >= 4


def test_stage_5_timestamp_alignment_invariant():
    """Verify that start <= end and monotonicity are enforced without drift."""
    words_with_glitch = [
        {"text": "One", "start": 0.0, "end": 0.5, "type": "word"},
        {"text": "Two", "start": 0.45, "end": 0.40, "type": "word"},  # Inverted end < start
        {"text": "Three", "start": 0.30, "end": 0.8, "type": "word"}  # Non-monotonic start
    ]

    validator = MultiStageValidator(use_small_model=False)
    fixed, all_valid = validator._stage_5_timestamp_invariant_guard(words_with_glitch)

    assert all_valid is False  # Flagged glitch
    # Repaired to monotonic valid bounds
    assert fixed[0]["start"] <= fixed[0]["end"]
    assert fixed[1]["start"] <= fixed[1]["end"]
    assert fixed[2]["start"] <= fixed[2]["end"]
    assert fixed[0]["start"] <= fixed[1]["start"] <= fixed[2]["start"]


def test_validate_project_endpoint(client):
    """Test POST /api/projects/{id}/validate API endpoint."""
    # Create test project
    proj = store.create_project(
        name="Validation API Test",
        media_url="/media/test.mp4",
        duration=3.0,
        transcript_data={
            "caption_blocks": [
                {
                    "id": "cap_1",
                    "start": 0.0,
                    "end": 1.2,
                    "text": "kiya apane lokal setup",
                    "words": [
                        {"text": "kiya", "start": 0.0, "end": 0.3, "type": "word"},
                        {"text": "apane", "start": 0.3, "end": 0.6, "type": "word"},
                        {"text": "lokal", "start": 0.6, "end": 0.9, "type": "word"},
                        {"text": "setup", "start": 0.9, "end": 1.2, "type": "word"}
                    ]
                }
            ]
        },
        project_id="test_validation_endpoint"
    )

    res = client.post(f"/api/projects/{proj['id']}/validate?use_small_model=true")
    assert res.status_code == 200
    data = res.json()

    assert "validation_report" in data
    report = data["validation_report"]
    assert report["timing_invariant_passed"] is True
    assert len(report["stages_passed"]) == 5

    # Verify that 'lokal' was corrected to 'local'
    blocks = data["caption_blocks"]
    assert any("local" in b["text"].lower() for b in blocks)
