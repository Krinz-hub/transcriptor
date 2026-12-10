"""
Local Whisper ASR Transcription Pipeline with Word-Level Timestamps.
Spec Reference: Section 5.3 (ElevenLabs Scribe v2 schema compatibility) & Section 9.3.
Uses faster-whisper with VAD and word-level timestamps, passing output through HinglishEngine.
"""

import os
import wave
import numpy as np
from typing import Dict, List, Any, Optional, Callable

from faster_whisper import WhisperModel
from src.asr.audio_utils import (
    extract_audio_wav,
    get_media_metadata,
    compute_loudness_curve,
    align_words_to_acoustic_flow,
)
from src.asr.hinglish_engine import HinglishEngine
from src.asr.validator import MultiStageValidator


DEFAULT_ASR_MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
HINGLISH_CODE_MIXED_PROMPT = (
    "Haan ji dosto, aaj ke video mein hum discuss karenge ki ye system practically kaise kaam karta hai. "
    "So basically jab Hindi aur English mix hoti hai, clear Roman Hinglish aur accurate English spelling dono preserve honi chahiye."
)
ENGLISH_INITIAL_PROMPT = "Hello everyone, this is an English video."

# Cache model instances in memory for zero-latency subsequent transcriptions
_LOADED_MODELS: Dict[str, WhisperModel] = {}


def get_whisper_model(model_name: str = DEFAULT_ASR_MODEL, device: str = "cpu") -> WhisperModel:
    global _LOADED_MODELS
    # Resolve aliases
    if model_name in ("turbo", "large-v3-turbo"):
        model_name = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
    elif model_name == "large-v3":
        model_name = "Systran/faster-whisper-large-v3"
        
    key = f"{model_name}_{device}"
    if key not in _LOADED_MODELS:
        _LOADED_MODELS[key] = WhisperModel(
            model_name,
            device=device,
            compute_type="int8",
            cpu_threads=8
        )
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
        language_hint: Optional[str] = "hi",
        script_mode: str = "roman",
        no_fillers: bool = False,
        censor_profanity: bool = False,
        timing_shift_ms: float = 0.0,
        user_dictionary: Optional[Dict[str, str]] = None,
        words_per_line: int = 4,
        max_chars: int = 0,
        enable_validation: bool = True,
        use_small_model: bool = True,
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
        base_dir = os.path.dirname(media_path)
        base_name = os.path.splitext(os.path.basename(media_path))[0]
        temp_wav_path = os.path.join(base_dir, f"{base_name}_temp_16k.wav")
        extract_audio_wav(media_path, temp_wav_path)

        try:
            # 2. Load audio samples and compute frame-level perceptual loudness for acoustic alignment
            report_progress("Analyzing Audio", "Computing acoustic loudness curve...", 12.0)
            audio_samples = load_audio_numpy(temp_wav_path)
            loudness = compute_loudness_curve(temp_wav_path, hop_sec=0.010, win_sec=0.025)

            # 3. Transcribe with Whisper (auto-detect for code-mixed Hinglish avoids forced-Devanagari mangling)
            is_hinglish = language_hint in ("hi", "hinglish", None, "auto")
            whisper_lang = None if is_hinglish else "en"
            initial_prompt = HINGLISH_CODE_MIXED_PROMPT if is_hinglish else ENGLISH_INITIAL_PROMPT
            if user_dictionary:
                dict_terms = ", ".join(list(dict.fromkeys(user_dictionary.values()))[:25])
                if dict_terms:
                    initial_prompt = f"{initial_prompt} Vocabulary: {dict_terms}."

            report_progress("Loading Model", f"Loading {short_model}...", 18.0)
            model = get_whisper_model(target_model)
            report_progress("Transcribing Speech", f"Transcribing speech with {short_model}...", 22.0)
            segments, info = model.transcribe(
                audio_samples,
                language=whisper_lang,
                task="transcribe",
                initial_prompt=initial_prompt,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=220, speech_pad_ms=120),
                word_timestamps=True,
                beam_size=5,
                best_of=5,
                temperature=[0.0, 0.2, 0.4],
                compression_ratio_threshold=2.2,
                log_prob_threshold=-1.0,
                no_speech_threshold=0.55,
                condition_on_previous_text=True
            )

            # 4. Extract raw word tokens & refine boundaries using acoustic speech flow
            total_dur = float(info.duration) if (info and getattr(info, "duration", 0)) else (len(audio_samples) / 16000.0)
            raw_words = []
            prev_end = 0.0

            for segment in segments:
                seg_words = [w for w in (segment.words or []) if w.word and w.word.strip()]
                if not seg_words:
                    continue

                seg_start = max(prev_end, float(seg_words[0].start))
                seg_end = max(seg_start + 0.06 * len(seg_words), float(seg_words[-1].end))
                if total_dur > 0:
                    asr_frac = min(1.0, seg_end / total_dur)
                    report_progress(
                        "Transcribing & Aligning",
                        f"Transcribing speech ({int(round(asr_frac * 100))}% · {seg_end:.1f}s / {total_dur:.1f}s)...",
                        22.0 + asr_frac * 58.0
                    )

                aligned_tokens = align_words_to_acoustic_flow(
                    seg_start,
                    seg_end,
                    [w.word.strip() for w in seg_words],
                    loudness,
                    hop_sec=0.010,
                    min_word_dur=0.06,
                    vad_silence_trim=True
                )

                for idx, w in enumerate(seg_words):
                    word_str = w.word.strip()
                    w_s = float(w.start)
                    w_e = float(w.end)
                    if idx < len(aligned_tokens):
                        a_s = aligned_tokens[idx]["start"]
                        a_e = aligned_tokens[idx]["end"]
                        # Blend Whisper cross-attention timing (45%) with acoustic speech energy flow (55%)
                        if seg_start <= w_s <= w_e <= seg_end + 0.15:
                            blended_s = 0.45 * w_s + 0.55 * a_s
                            blended_e = 0.45 * w_e + 0.55 * a_e
                        else:
                            blended_s, blended_e = a_s, a_e
                    else:
                        blended_s, blended_e = w_s, w_e

                    blended_s = max(prev_end, round(blended_s, 3))
                    blended_e = max(blended_s + 0.05, round(blended_e, 3))
                    prev_end = blended_e

                    raw_words.append({
                        "text": word_str,
                        "start": blended_s,
                        "end": blended_e,
                        "type": "word"
                    })
                    raw_words.append({
                        "text": " ",
                        "start": blended_e,
                        "end": blended_e,
                        "type": "spacing"
                    })

            # 5. Process through HinglishEngine
            report_progress("Hinglish Cleanup", "Normalizing Hinglish & English spellings...", 83.0)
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
            if enable_validation:
                report_progress("AI Validation", "Running 5-stage spelling & timestamp verification...", 90.0)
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
                "language_code": info.language if info else "hin",
                "text": clean_text,
                "words": processed_words,
                "caption_blocks": caption_blocks,
                "detected_pauses": pauses,
                "validation_report": validation_report_dict,
                "duration": round(float(info.duration if info else 0.0), 3)
            }
        finally:
            if os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except OSError:
                    pass
