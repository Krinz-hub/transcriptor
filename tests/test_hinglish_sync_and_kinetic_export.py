"""
Regression tests for Hinglish lexicon preservation, pause-aware chunking,
adaptive fast/slow kinetic animation curves, and drift-free RGBA export.
"""

import os
import subprocess
from src.asr.hinglish_engine import HinglishEngine
from src.asr.validator import MultiStageValidator
from src.export.renderer import LocalRenderer, compute_word_animation_state


def test_english_words_not_corrupted_by_hinglish_canonical_rules():
    engine = HinglishEngine()
    validator = MultiStageValidator(use_small_model=False)
    raw = [
        {"text": "bad", "start": 0.0, "end": 0.25, "type": "word"},
        {"text": "audio", "start": 0.25, "end": 0.50, "type": "word"},
        {"text": "kise", "start": 0.50, "end": 0.75, "type": "word"},
        {"text": "sync", "start": 0.75, "end": 1.00, "type": "word"},
    ]
    processed = engine.process_words(raw, script_mode="roman")
    validated, _ = validator.validate_and_enhance(processed, script_mode="roman")
    texts = [w["text"].lower() for w in validated if w.get("type") == "word"]
    assert texts == ["bad", "audio", "kise", "sync"]


def test_pause_and_punctuation_aware_caption_chunking():
    engine = HinglishEngine()
    words = [
        {"text": "Aaj", "start": 0.0, "end": 0.2, "type": "word"},
        {"text": "dekho.", "start": 0.2, "end": 0.4, "type": "word"},
        {"text": "Phir", "start": 0.45, "end": 0.65, "type": "word"},
        {"text": "sync", "start": 1.10, "end": 1.30, "type": "word"},  # 0.45s pause before this
        {"text": "karenge", "start": 1.30, "end": 1.60, "type": "word"},
    ]
    blocks = engine.chunk_into_caption_blocks(words, words_per_line=4)
    assert [b["text"] for b in blocks] == ["Aaj dekho.", "Phir", "sync karenge"]


def test_adaptive_kinetic_animation_caps_slow_attack_and_handles_fast_words():
    # Fast 60ms word reaches peak quickly inside its short window
    fast_scale, _, _, _ = compute_word_animation_state("pop", elapsed=0.03, word_dur=0.06, height=1080)
    assert fast_scale > 1.10

    # Slow 1.5s word finishes pop attack by 0.20s and settles cleanly instead of dragging
    slow_settled_scale, _, _, _ = compute_word_animation_state("pop", elapsed=0.25, word_dur=1.5, height=1080)
    assert slow_settled_scale == 1.0

    # Hormozi settles elevated and scaled
    h_scale, h_off, _, _ = compute_word_animation_state("hormozi", elapsed=0.20, word_dur=1.0, height=1080)
    assert h_scale > 1.10
    assert h_off < 0


def test_kinetic_mov_export_exact_duration_no_ffconcat_drift(tmp_path):
    blocks = [
        {
            "id": "c1",
            "start": 0.1,
            "end": 0.5,
            "text": "fast burst words here now",
            "words": [
                {"text": "fast", "start": 0.10, "end": 0.12, "type": "word"},
                {"text": "burst", "start": 0.12, "end": 0.14, "type": "word"},
                {"text": "words", "start": 0.14, "end": 0.16, "type": "word"},
                {"text": "here", "start": 0.16, "end": 0.30, "type": "word"},
                {"text": "now", "start": 0.30, "end": 0.50, "type": "word"},
            ],
        }
    ]
    out_mov = str(tmp_path / "kinetic_fast.mov")
    LocalRenderer.render_transparent_mov(
        output_path=out_mov,
        caption_blocks=blocks,
        style={"animation": "hormozi", "active_color": "#D4FF3F", "font_size": 90},
        duration=1.5,
        aspect_ratio="16:9",
        fps=30,
    )
    assert os.path.exists(out_mov)
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", out_mov]
    ).decode().strip()
    assert abs(float(probe) - 1.5) < 0.08


def test_job_progress_endpoint_reports_live_steps():
    from fastapi.testclient import TestClient
    from src.server import app, _set_job

    client = TestClient(app)
    r0 = client.get("/api/jobs/nonexistent_job_123")
    assert r0.status_code == 200
    assert r0.json()["step_key"] == "uploading"

    _set_job("job_test_live", "proxy", "Generating Preview Proxy...", "Encoding 720p preview (45%)...", 24.6)
    r1 = client.get("/api/jobs/job_test_live")
    assert r1.status_code == 200
    data = r1.json()
    assert data["step_key"] == "proxy"
    assert data["title"] == "Generating Preview Proxy..."
    assert "45%" in data["detail"]
    assert data["percent"] == 24.6


def test_word_slide_in_matches_talking_speed_and_inter_times_pairing(tmp_path):
    from src.export.renderer import _find_active_block_and_word

    # Fast word (80ms) vs slow word (700ms)
    _, off_fast_mid, alpha_fast_mid, _ = compute_word_animation_state("word_slide_in", elapsed=0.04, word_dur=0.08, height=1080)
    _, off_slow_mid, alpha_slow_mid, _ = compute_word_animation_state("word_slide_in", elapsed=0.04, word_dur=0.70, height=1080)
    # Fast word finishes more of its slide-in earlier than slow word at the same elapsed time
    assert off_fast_mid < off_slow_mid
    assert alpha_fast_mid > alpha_slow_mid

    blocks = [
        {
            "id": "c1",
            "start": 0.0,
            "end": 1.0,
            "text": "Inter meets Times",
            "words": [
                {"text": "Inter", "start": 0.0, "end": 0.3, "type": "word"},
                {"text": "meets", "start": 0.3, "end": 0.6, "type": "word"},
                {"text": "Times", "start": 0.6, "end": 1.0, "type": "word", "is_highlight": True},
            ],
        }
    ]
    # At t=0.35s, only words 0 and 1 have started; word 2 ("Times") is still hidden
    _, active_idx, _, word_states = _find_active_block_and_word(blocks, 0.35, "word_slide_in", 1080)
    assert active_idx == 1
    assert set(word_states.keys()) == {0, 1}

    out_mov = str(tmp_path / "inter_times_slide.mov")
    LocalRenderer.render_transparent_mov(
        output_path=out_mov,
        caption_blocks=blocks,
        style={
            "font_family": "Inter + Times New Roman MT",
            "animation": "word_slide_in",
            "active_color": "#D4FF3F",
            "keyword_color": "#FFDF00",
            "font_size": 105,
        },
        duration=1.2,
        aspect_ratio="16:9",
        fps=30,
    )
    assert os.path.exists(out_mov)
    assert os.path.getsize(out_mov) > 5000


def test_export_endpoint_updates_live_job_progress(tmp_path):
    from fastapi.testclient import TestClient
    from src.server import app, store

    p = store.create_project(
        name="ExportProgressTest",
        media_url="/media/sample.mp4",
        duration=2.0,
        transcript_data={
            "caption_blocks": [
                {
                    "id": "c1",
                    "start": 0.2,
                    "end": 1.2,
                    "text": "Smooth export progress",
                    "words": [
                        {"text": "Smooth", "start": 0.2, "end": 0.5, "type": "word"},
                        {"text": "export", "start": 0.5, "end": 0.8, "type": "word"},
                        {"text": "progress", "start": 0.8, "end": 1.2, "type": "word"},
                    ],
                }
            ]
        },
    )
    client = TestClient(app)
    job_id = "export_prog_test_1"
    res = client.post(
        "/api/export",
        json={
            "project_id": p["id"],
            "fmt": "mov",
            "range_on": True,
            "range_from": 0.0,
            "range_to": 1.5,
            "custom_dir": str(tmp_path),
            "custom_filename": "prog_test",
            "job_id": job_id,
        },
    )
    assert res.status_code == 200
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["done"] is True
    assert job["percent"] == 100.0
    assert job["step_key"] == "done"
    store.delete_project(p["id"])


def test_essential_word_pairing_and_disable_highlight():
    from src.export.renderer import select_essential_word_indices, render_caption_image

    words = [
        {"text": "Ab", "start": 0.0, "end": 0.2, "type": "word"},
        {"text": "what", "start": 0.2, "end": 0.4, "type": "word"},
        {"text": "the", "start": 0.4, "end": 0.6, "type": "word"},
        {"text": "highlight", "start": 0.6, "end": 1.0, "type": "word"},
    ]
    essential = select_essential_word_indices(words)
    # Only the essential word 'highlight' (idx 3) gets Times New Roman MT; stopwords stay Inter
    assert essential == {3}

    block = {"id": "b1", "start": 0.0, "end": 1.0, "text": "Ab what the highlight", "words": words}
    im = render_caption_image(
        block,
        active_idx=1,
        style={
            "font_family": "Inter + Times New Roman MT",
            "text_color": "#FFFFFF",
            "active_color": "#D4FF3F",
            "keyword_color": "#FFDF00",
            "disable_highlight": True,
        },
        width=640,
        height=360,
    )
    colors = im.getcolors(maxcolors=20000)
    assert not any(c[1][:3] == (212, 255, 63) for c in colors if c[1][3] > 0)
    assert any(c[1][:3] == (255, 255, 255) for c in colors if c[1][3] > 0)
