"""
Local Whisper ASR Transcription Pipeline with Word-Level Timestamps.
Spec Reference: Section 5.3 (ElevenLabs Scribe v2 schema compatibility) & Section 9.3.
Uses faster-whisper with VAD and word-level timestamps, passing output through HinglishEngine.
"""

import os
import wave
import numpy as np
from typing import Dict, List, Any, Optional

from faster_whisper import WhisperModel
from src.asr.audio_utils import extract_audio_wav, get_media_metadata
from src.asr.hinglish_engine import HinglishEngine
from src.asr.validator import MultiStageValidator


DEFAULT_ASR_MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
HINGLISH_CODE_MIXED_PROMPT = (
    "So hi guys, this video is basically my LinkedIn rewind for the last one and a half months. "
    "Main last 1-1.5 mahine se koi projects upload nahi kar raha hoon, shayad 2 mahine bhi ho gaye hon. "
    "Kyunki mera jo main focus tha is time pe projects pe tha, lekin posting pe nahi tha, kyunki main bade projects kar raha tha. "
    "And bade projects mein mera research work bhi chal raha tha. Research work matlab main khud seekhna chah raha tha ki scratch se cheezein kaise hoti hain. "
    "Maine transformers seekhe, LLMs seekhe, RAG seekha. Local Qwen Organizer LLM, fine-tuned model, 1200 MB VRAM, GPU. "
    "multimodal orchestrator, intent router, intent classifier, Unity 6.0 game engine, Claude MCP Blender, API services, DGX Spark lab, SFT, Asterisk IP calling agent, PIET Playwright, "
    "GAN, diffusion networks, DALL-E UNet rescaling 1080p, Raspberry Pi robot, GitHub repo captions."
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
        use_small_model: bool = True
    ) -> Dict[str, Any]:
        """
        Extracts audio, transcribes with faster-whisper, and applies HinglishEngine
        plus MultiStageValidator (repetition filter, tech lexicon, 0.5B small model).
        Returns payload matching ElevenLabs Scribe v2 schema (Spec Section 5.3)
        plus structured caption blocks for the timeline.
        """
        target_model = model_name or self.default_model
        
        # 1. Extract audio WAV
        base_dir = os.path.dirname(media_path)
        base_name = os.path.splitext(os.path.basename(media_path))[0]
        temp_wav_path = os.path.join(base_dir, f"{base_name}_temp_16k.wav")
        extract_audio_wav(media_path, temp_wav_path)

        try:
            # 2. Load audio samples
            audio_samples = load_audio_numpy(temp_wav_path)
            
            # 3. Transcribe with Whisper (strictly task='transcribe' to prevent translating Hindi to English)
            is_hinglish = language_hint in ("hi", "hinglish", None, "auto")
            whisper_lang = "hi" if is_hinglish else "en"
            initial_prompt = HINGLISH_CODE_MIXED_PROMPT if is_hinglish else ENGLISH_INITIAL_PROMPT

            model = get_whisper_model(target_model)
            segments, info = model.transcribe(
                audio_samples,
                language=whisper_lang,
                task="transcribe",
                initial_prompt=initial_prompt,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=250),
                word_timestamps=True,
                beam_size=1,
                condition_on_previous_text=False
            )

            # 4. Extract raw word tokens with spacing
            raw_words = []
            full_text_parts = []
            
            for segment in segments:
                for w in segment.words:
                    word_str = w.word.strip()
                    if not word_str:
                        continue
                    full_text_parts.append(word_str)
                    raw_words.append({
                        "text": word_str,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "type": "word"
                    })
                    # Scribe v2 spacing token
                    raw_words.append({
                        "text": " ",
                        "start": round(float(w.end), 3),
                        "end": round(float(w.end) + 0.02, 3),
                        "type": "spacing"
                    })

            # 5. Process through HinglishEngine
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
