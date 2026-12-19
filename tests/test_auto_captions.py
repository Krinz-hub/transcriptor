"""Regression coverage for auto routing, preview reuse and new word effects."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src import server
from src.asr import transcriber
from src.export.renderer import render_caption_image


@pytest.mark.parametrize("detected,text,expected,script", [
    ("en", "team projects", "team projects", "latin"),
    ("hi", "नमस्ते दोस्तों", "namaste dosto", "roman"),
    ("ur", "वीडियो editing", "video editing", "roman"),
])
def test_auto_upload(monkeypatch, detected, text, expected, script):
    class Model:
        def detect_language(self, **kwargs):
            return detected, .99, [(detected, .99)]

        def transcribe(self, samples, language, **kwargs):
            assert language == ("en" if detected == "en" else "hi")
            words = [SimpleNamespace(word=w, start=i*.4, end=(i+1)*.4) for i,w in enumerate(text.split())]
            return [SimpleNamespace(words=words)], SimpleNamespace(language=language, duration=14)

    monkeypatch.setattr(transcriber, "get_whisper_model", lambda _: Model())
    with TestClient(server.app) as client:
        with Path("static/media/sample.mp4").open("rb") as f:
            response = client.post("/api/projects/upload", files={"file": ("clip.mp4", f)})
        assert response.status_code == 200, response.text
        project = response.json()
        assert project["settings"]["script_mode"] == script
        assert project["media_url"].endswith("_orig.mp4")
        assert project["caption_blocks"][0]["text"].lower() == expected
        assert client.delete("/api/projects/"+project["id"]).status_code == 200
        assert not Path(project["original_media_path"]).exists()


def test_invalid_upload_leaves_no_media():
    with TestClient(server.app) as client:
        response = client.post("/api/projects/upload", files={"file": ("bad.mp4", b"invalid")})
    assert response.status_code == 422
    assert not list(Path(server.MEDIA_UPLOAD_DIR).glob("up_*"))


def test_preset_frames():
    block = {"words": [{"text": "one"}, {"text": "two"}, {"text": "three"}]}

    def frame(animation, index):
        return render_caption_image(block, index, {
            "animation": animation, "font_family": "Inter", "active_color": "#8850ff",
            "outline_width": 0, "glow_percent": 0,
        }, 720, 1280)

    def purple(image):
        return sum(n for n,c in image.getcolors(100000) if c[:3] == (136,80,255))

    assert purple(frame("karaoke", 1)) > purple(frame("karaoke", 0))
    assert purple(frame("marker", 1)) > purple(frame("karaoke", 1))
    left, _, right, _ = frame("solo", 1).getbbox()
    assert abs((left + right)/2 - 360) < 8
    assert right-left < 200


def test_roman_spellings_do_not_change_unrelated_words():
    from src.asr.hinglish_engine import HinglishEngine

    engine = HinglishEngine()
    words = [
        {"text": text, "start": i, "end": i + 1, "type": "word"}
        for i, text in enumerate("भाई उसकी मूवी team projects".split())
    ]
    result = engine.process_words(words)
    assert [w["text"] for w in result] == ["bhai", "uski", "movie", "team", "projects"]
    assert [w["start"] for w in result] == list(range(len(words)))
