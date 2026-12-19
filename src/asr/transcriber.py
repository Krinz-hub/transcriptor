"""
Local Whisper ASR Transcription Pipeline with Word-Level Timestamps.
Spec Reference: Section 5.3 (ElevenLabs Scribe v2 schema compatibility) & Section 9.3.
Uses faster-whisper with VAD and word-level timestamps, passing output through HinglishEngine.
"""

import os
import wave
import tempfile
import threading
import numpy as np
from typing import Dict, List, Any, Optional, Callable

from faster_whisper import WhisperModel
from src.asr.audio_utils import extract_audio_wav
from src.asr.timing import refine_starts, speech_cuts
from src.asr.hinglish_engine import HinglishEngine
from src.asr.validator import MultiStageValidator


DEFAULT_ASR_MODEL = "small"
HINGLISH_CODE_MIXED_PROMPT = (
    "Namaste dosto, aaj hum ek naya video bana rahe hain. Aapko ye kaise laga? "
    "Hum yahan Hindi aur English dono mein baat karte hain."
)
ENGLISH_INITIAL_PROMPT = "Hello everyone, this is an English video."

_MODEL_LOCK = threading.Lock()
_LOADED_MODELS: Dict[str, WhisperModel] = {}


def get_whisper_model(model_name: str = DEFAULT_ASR_MODEL, device: str = "cpu") -> WhisperModel:
    # Resolve aliases
    if model_name in ("turbo", "large-v3-turbo"):
        model_name = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
    elif model_name == "large-v3":
        model_name = "Systran/faster-whisper-large-v3"
        
    key = f"{model_name}_{device}"
    with _MODEL_LOCK:
        if key not in _LOADED_MODELS:
            _LOADED_MODELS.clear()
            options = dict(device=device, compute_type="int8", cpu_threads=min(6, os.cpu_count() or 4))
            # Prefer a cached snapshot without making a network request.
            try:
                model = WhisperModel(model_name, local_files_only=True, **options)
            except OSError:
                model = WhisperModel(model_name, **options)
            _LOADED_MODELS[key] = model
        return _LOADED_MODELS[key]


def load_audio_numpy(wav_path: str) -> np.ndarray:
    """Loads 16kHz mono 16-bit WAV into float32 numpy array [-1.0, 1.0]."""
    with wave.open(wav_path, 'rb') as wf:
        n_frames = wf.getnframes()
        data = wf.readframes(n_frames)
        samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        return samples


class LocalTranscriber:
    def __init__(self, default_model: str = DEFAULT_ASR_MODEL):
        self.default_model = default_model

    def transcribe_media(
        self,
        media_path: str,
        model_name: Optional[str] = None,
        language_hint: Optional[str] = "auto",
        script_mode: str = "roman",
        no_fillers: bool = False,
        censor_profanity: bool = False,
        timing_shift_ms: float = 0.0,
        user_dictionary: Optional[Dict[str, str]] = None,
        words_per_line: int = 4,
        max_chars: int = 0,
        enable_validation: bool = True,
        use_small_model: bool = False,
        progress_callback: Optional[Callable[[str, str, Optional[float]], None]] = None
    ) -> Dict[str, Any]:
        """
        Extracts audio, transcribes with faster-whisper, and applies HinglishEngine
        plus MultiStageValidator (repetition filter, tech lexicon, 0.5B small model).
        Returns payload matching ElevenLabs Scribe v2 schema (Spec Section 5.3)
        plus structured caption blocks for the timeline.
        """
        def report_progress(stage: str, detail: str, pct: Optional[float] = None):
            if progress_callback:
                try:
                    progress_callback(stage, detail, pct)
                except Exception:
                    pass

        target_model = model_name or self.default_model
        short_model = target_model.split("/")[-1]

        # 1. Extract audio WAV
        report_progress("Extracting Audio", "Extracting 16kHz mono WAV audio...", 5.0)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav:
            temp_wav_path = wav.name
        try:
            extract_audio_wav(media_path, temp_wav_path)
            # 2. Decode once for recognition and waveform alignment
            report_progress("Analyzing Audio", "Reading speech samples...", 12.0)
            audio_samples = load_audio_numpy(temp_wav_path)
            if not len(audio_samples) or np.max(np.abs(audio_samples)) < .0001:
                return {"model": f"whisper_{target_model}", "language_code": None,
                        "script_mode": script_mode, "text": "", "words": [], "caption_blocks": [],
                        "detected_pauses": [], "validation_report": {}, "duration": len(audio_samples)/16000}

            report_progress("Loading model", f"Opening {short_model}. First use downloads the model.", 18.0)
            model = get_whisper_model(target_model)
            if language_hint in (None, "auto"):
                report_progress("Detecting language", "Listening for English or Hinglish", 20.0)
                _, _, scores = model.detect_language(audio=audio_samples[:16000 * 60], vad_filter=True)
                scores = dict(scores)
                # Whisper often classifies Hindi speech as Urdu.
                is_hinglish = scores.get("hi", 0) + scores.get("ur", 0) > scores.get("en", 0)
            else:
                is_hinglish = language_hint in ("hi", "hinglish")
            whisper_lang = "hi" if is_hinglish else "en"
            if not is_hinglish:
                script_mode = "latin"
            initial_prompt = HINGLISH_CODE_MIXED_PROMPT if is_hinglish else ENGLISH_INITIAL_PROMPT
            # Use custom spellings only on recognized words. Lists of names
            # in a Whisper prompt can be echoed as invented speech.
            report_progress("Transcribing Speech", f"Transcribing speech with {short_model}...", 22.0)
            # A dense Hinglish monologue can exhaust the decoder before it
            # reaches the end of a window. Split the larger models at pauses,
            # keep the entire waveform and restore absolute word timestamps.
            total_dur = len(audio_samples) / 16000
            cuts = speech_cuts(audio_samples) if is_hinglish and (
                "turbo" in short_model or "large" in short_model
            ) else [0]
            # After cutting at a pause, aggressive VAD can trim both sides
            # again. Preserve breaths and short connecting words, but keep
            # speech detection enabled so silent sections stay empty.
            vad = (dict(min_silence_duration_ms=800, speech_pad_ms=400)
                   if len(cuts) > 1 else dict(min_silence_duration_ms=220, speech_pad_ms=120))
            recognized = []
            for begin, stop in zip(cuts, cuts[1:] + [len(audio_samples)]):
                offset = begin / 16000
                segments, _ = model.transcribe(
                    audio_samples[begin:stop],
                    language=whisper_lang,
                    task="transcribe",
                    initial_prompt=initial_prompt,
                    vad_filter=True,
                    vad_parameters=vad,
                    word_timestamps=True,
                    beam_size=3,
                    best_of=3,
                    no_repeat_ngram_size=14 if is_hinglish else 0,
                    temperature=0.0,
                    compression_ratio_threshold=2.2,
                    log_prob_threshold=-1.0,
                    no_speech_threshold=0.55,
                    condition_on_previous_text=False
                )
                for segment in segments:
                    seg_words = [w for w in (segment.words or []) if w.word and w.word.strip()]
                    if not seg_words:
                        continue
                    seg_end = offset + float(seg_words[-1].end)
                    report_progress(
                        "Transcribing & Aligning",
                        f"Transcribing speech ({seg_end:.1f}s / {total_dur:.1f}s)...",
                        22.0 + min(1.0, seg_end / total_dur) * 58.0
                    )
                    recognized.extend({
                        "text": w.word.strip(),
                        "start": offset + float(w.start),
                        "end": min(stop / 16000, offset + float(w.end)),
                        "type": "word",
                    } for w in seg_words if 0 <= w.start < (stop-begin) / 16000)

            raw_words = []
            for word in refine_starts(recognized, audio_samples, total_dur):
                raw_words.append(word)
                raw_words.append({
                    "text":" ", "start":word["end"], "end":word["end"], "type":"spacing"
                })

            # 5. Process through HinglishEngine
            report_progress("Cleaning captions", "Checking spelling...", 83.0)
            engine = HinglishEngine(project_dictionary=user_dictionary)
            processed_words = engine.process_words(
                raw_words,
                script_mode=script_mode,
                no_fillers=no_fillers,
                censor_profanity=censor_profanity,
                timing_shift_ms=timing_shift_ms
            )

            # 6. Apply Multi-Stage Validation Pipeline (Lexicon + Small 0.5B Model + Invariants)
            validation_report_dict = {}
            if enable_validation and is_hinglish:
                report_progress("Checking captions", "Checking spelling and timing...", 90.0)
                validator = MultiStageValidator(
                    user_dictionary=user_dictionary,
                    use_small_model=use_small_model
                )
                processed_words, val_report = validator.validate_and_enhance(
                    processed_words,
                    script_mode=script_mode
                )
                validation_report_dict = val_report.to_dict()

            # Reconstruct clean full text from words
            word_tokens_only = [w for w in processed_words if w.get("type") == "word"]
            clean_text = " ".join([w["text"] for w in word_tokens_only])

            # 7. Detect silence pauses for cutting
            pauses = engine.detect_pauses(processed_words, pause_threshold_sec=0.3)

            # 8. Chunk into caption blocks for the timeline
            report_progress("Building Timeline", "Chunking captions onto timeline...", 97.0)
            caption_blocks = engine.chunk_into_caption_blocks(
                processed_words,
                words_per_line=words_per_line,
                max_chars=max_chars
            )

            return {
                "model": f"whisper_{target_model}",
                "language_code": whisper_lang,
                "script_mode": script_mode,
                "text": clean_text,
                "words": processed_words,
                "caption_blocks": caption_blocks,
                "detected_pauses": pauses,
                "validation_report": validation_report_dict,
                "duration": round(total_dur, 3)
            }
        finally:
            if os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except OSError:
                    pass
