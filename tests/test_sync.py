import numpy as np
from src.asr.timing import refine_starts
from src.export.sound import make_stem


def test_onsets_and_rapid_speech():
    audio = np.zeros(32000, dtype="f")
    audio[3500] = 1
    audio[8000:12800] = 0.6
    audio[19200:29200] = 0.35
    words = [
        dict(start=t, end=e) for t, e in [(0, 0.85), (0.85, 1.4), (1.4, 1.55), (1.4, 3)]
    ]
    aligned = refine_starts(words, audio, 2)
    assert abs(aligned[0]["start"] - 0.5) < 0.025
    assert abs(aligned[1]["start"] - 1.2) < 0.025
    assert aligned[2]["start"] < aligned[3]["start"]
    assert aligned[-1]["end"] == 2
    assert all(a["end"] <= b["start"] for a, b in zip(aligned, aligned[1:]))
    assert refine_starts(words[:2], np.ones_like(audio), 2) == words[:2]


def test_sfx_off_ignores_previously_saved_cues(tmp_path):
    path = tmp_path / "fx.wav"
    track = dict(
        enabled=False,
        id="ui_tap_01",
        volume=55,
        events=[dict(id="ui_tap_01", gain=1, time=0.1)],
    )
    assert not make_stem(path, track, 0, 1)
    assert not path.exists()
    track["enabled"] = True
    assert make_stem(path, track, 0, 1)


def test_silent_export_excludes_audio_stream(tmp_path):
    from src.asr.audio_utils import get_media_metadata
    from src.export.renderer import LocalRenderer

    for with_text in (False, True):
        output = tmp_path / f"silent{with_text}.mp4"
        words = [dict(text="One", start=0, end=0.4)]
        blocks = [dict(id="clip", start=0, end=0.4, words=words)] if with_text else []
        LocalRenderer.render_mp4(
            "static/media/sample.mp4",
            str(output),
            blocks,
            {},
            range_to=0.4,
            resolution_preset="720",
            include_audio=False,
            sfx_track=dict(
                id="ui_tap_01",
                volume=55,
                events=[dict(id="ui_tap_01", gain=1, time=0.1)],
            ),
        )
        codecs = get_media_metadata(str(output))["codecs"]
        assert codecs.get("video") and not codecs.get("audio")


def test_speech_cuts_keep_continuous_speech_and_short_clips_intact():
    from src.asr.timing import speech_cuts

    samples = np.full(36 * 16000, 0.3, dtype="f")
    assert speech_cuts(samples) == [0]
    samples[19 * 16000 : 21 * 16000] = 0
    assert speech_cuts(samples[: 22 * 16000]) == [0]
    cuts = speech_cuts(samples)
    assert len(cuts) == 2
    assert abs(cuts[1] / 16000 - 20) < 0.04


def test_hinglish_boundaries_preserve_timing_and_custom_spellings():
    from src.asr.hinglish_engine import HinglishEngine

    words = [
        dict(text=t, start=i / 5, end=(i + 1) / 5)
        for i, t in enumerate("Dr. Rao jis ke ghar US ka us. ki".split())
    ]
    words.insert(3, dict(type="spacing", text=" ", start=0.6, end=0.6))
    engine = HinglishEngine()
    result = engine.process_words(words)
    assert [w["text"] for w in result] == "Doctor Rao jiske ghar US ka us. ki".split()
    assert (result[2]["start"], result[2]["end"]) == (0.4, 0.8)
    assert engine.process_words(words, script_mode="latin")[2]["text"] == "jis"
    saved = HinglishEngine({"jis": "Jis"})
    assert saved.process_words(words)[2]["text"] == "Jis"
    words[2]["end"] = 0.45
    assert engine.process_words(words)[2]["text"] == "jis"
    assert engine.normalize_word("काफ़ी") == "kaafi"
    assert engine.normalize_word("dhup") == "dhoop"


def test_turbo_keeps_short_pauses_only_for_split_hinglish(monkeypatch):
    from src.asr import transcriber

    audio = np.full(32 * 16000, 0.3, dtype="f")
    audio[19 * 16000:20 * 16000] = 0
    calls = []

    class Model:
        def transcribe(self, samples, **kwargs):
            assert kwargs["vad_filter"]
            calls.append(kwargs["vad_parameters"])
            return [], None

    monkeypatch.setattr(transcriber, "get_whisper_model", lambda name: Model())
    monkeypatch.setattr(transcriber, "extract_audio_wav", lambda *args: None)
    monkeypatch.setattr(transcriber, "load_audio_numpy", lambda path: audio)
    model = transcriber.LocalTranscriber("turbo")
    for language in ("hinglish", "english"):
        model.transcribe_media("test.wav", language_hint=language, enable_validation=False)
    assert calls == [
        dict(min_silence_duration_ms=800, speech_pad_ms=400),
        dict(min_silence_duration_ms=800, speech_pad_ms=400),
        dict(min_silence_duration_ms=220, speech_pad_ms=120),
    ]


def test_brief_noise_between_pauses_respects_next_word():
    audio = np.zeros(16000, dtype="f")
    audio[4000:5120] = 0.1
    audio[8800:] = 0.6
    after_breath = [dict(start=0.1, end=0.7), dict(start=0.7, end=1)]
    assert abs(refine_starts(after_breath, audio, 1)[0]["start"] - 0.55) < 0.025
    separate = [dict(start=0.1, end=0.32), dict(start=0.5, end=1)]
    assert abs(refine_starts(separate, audio, 1)[0]["start"] - 0.25) < 0.025


def test_title_before_a_name_with_a_short_pause():
    from src.asr.hinglish_engine import HinglishEngine

    engine = HinglishEngine()
    words = [dict(text="Dr.", start=1, end=1.2), dict(text="Rao", start=1.5, end=2)]
    assert engine.process_words(words)[0]["text"] == "Doctor"
    words[1]["start"] = 1.7
    assert engine.process_words(words)[0]["text"] == "Dr."
