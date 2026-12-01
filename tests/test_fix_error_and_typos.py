import pytest
import os
import threading
import time
from src.storage.project_store import ProjectStore
from src.asr.hinglish_engine import HinglishEngine
from src.asr.validator import MultiStageValidator
from src.export.renderer import LocalRenderer
from src.export.subtitle_writer import filter_blocks_by_range

def test_concurrent_project_store_thread_safety(tmp_path):
    store = ProjectStore(projects_dir=str(tmp_path))
    p = store.create_project(name="Concurrent Test", media_url="/media/sample.mp4", duration=10.0)
    p_id = p["id"]

    errors = []

    def writer():
        for i in range(25):
            try:
                curr = store.get_project(p_id)
                curr["style"]["font_size"] = 50 + i
                store.save_project(p_id, curr)
                time.sleep(0.002)
            except Exception as e:
                errors.append(e)

    def reader():
        for _ in range(50):
            try:
                data = store.get_project(p_id)
                assert data is not None
                assert "id" in data
                time.sleep(0.001)
            except Exception as e:
                errors.append(e)

    t1 = threading.Thread(target=writer)
    t2 = threading.Thread(target=writer)
    t3 = threading.Thread(target=reader)
    t4 = threading.Thread(target=reader)

    t1.start()
    t2.start()
    t3.start()
    t4.start()

    t1.join()
    t2.join()
    t3.join()
    t4.join()

    assert len(errors) == 0, f"Thread safety errors encountered: {errors}"
    final = store.get_project(p_id)
    assert final is not None
    assert final["id"] == p_id

def test_typo_fixes_kiya_apne_local_and_agentic_tech():
    engine = HinglishEngine()
    validator = MultiStageValidator(use_small_model=False)

    raw_words = [
        {"text": "tem", "start": 36.5, "end": 36.7, "type": "word"},
        {"text": " ", "start": 36.7, "end": 36.72, "type": "spacing"},
        {"text": "posht", "start": 36.72, "end": 36.94, "type": "word"},
        {"text": " ", "start": 36.94, "end": 36.96, "type": "spacing"},
        {"text": "kiya", "start": 36.96, "end": 37.1, "type": "word"},
        {"text": " ", "start": 37.1, "end": 37.12, "type": "spacing"},
        {"text": "apane", "start": 37.12, "end": 37.3, "type": "word"},
        {"text": " ", "start": 37.3, "end": 37.32, "type": "spacing"},
        {"text": "lokal", "start": 37.32, "end": 37.6, "type": "word"},
        {"text": " ", "start": 37.6, "end": 37.62, "type": "spacing"},
        {"text": "ejana", "start": 37.62, "end": 37.9, "type": "word"},
        {"text": " ", "start": 37.9, "end": 37.92, "type": "spacing"},
        {"text": "tek", "start": 37.92, "end": 38.2, "type": "word"},
    ]

    processed = engine.process_words(raw_words)
    val_words, report = validator.validate_and_enhance(processed)
    blocks = engine.chunk_into_caption_blocks(val_words, words_per_line=3)

    texts = [b["text"] for b in blocks]
    full_sentence = " ".join(texts)

    assert "apne local" in full_sentence
    assert "apane lokal" not in full_sentence
    assert "agentic tech" in full_sentence

def test_renderer_range_clamping_no_blank_skipping(tmp_path):
    caption_blocks = [
        {"id": "c1", "start": 35.5, "end": 37.0, "text": "Maine last time post"},
        {"id": "c2", "start": 37.0, "end": 38.5, "text": "apne local agentic"}
    ]
    style = {"font_size": 80, "position_y": 80}
    out_mov = str(tmp_path / "test_range.mov")

    LocalRenderer.render_transparent_mov(
        output_path=out_mov,
        caption_blocks=caption_blocks,
        style=style,
        duration=5.0,
        aspect_ratio="16:9",
        range_from=35.0,
        range_to=40.0
    )

    assert os.path.exists(out_mov)
    assert os.path.getsize(out_mov) > 1000
