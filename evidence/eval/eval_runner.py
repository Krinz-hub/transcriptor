"""
Hinglish Accuracy Evaluation Runner.
Requirement:
- Evaluates 10-20 Hinglish test audio clips with reference transcripts in evidence/eval/.
- Computes:
  1. Word Error Rate (WER)
  2. Character Error Rate (CER)
  3. Spelling-consistency score
  4. English-span preservation rate
- Compares across model sizes (tiny vs large-v3-turbo vs large-v3)
  and with vs without the Hinglish accuracy & spelling layer.
"""

import os
import json
import re
from typing import List, Dict, Any, Tuple
from faster_whisper import WhisperModel
from src.asr.transcriber import load_audio_numpy
from src.asr.hinglish_engine import HinglishEngine
from src.asr.lexicon import CANONICAL_SPELLINGS, ENGLISH_PRESERVED_WORDS

EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
CLIPS_DIR = os.path.join(EVAL_DIR, "clips")
REFERENCES_FILE = os.path.join(EVAL_DIR, "references.json")
RESULTS_FILE = os.path.join(EVAL_DIR, "eval_results.json")


def levenshtein_distance(s1: List[str], s2: List[str]) -> int:
    """Calculates Levenshtein edit distance between two sequences."""
    m, n = len(s1), len(s2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if s1[i - 1] == s2[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(
                    dp[i - 1][j],      # deletion
                    dp[i][j - 1],      # insertion
                    dp[i - 1][j - 1]   # substitution
                )
    return dp[m][n]


def compute_wer(ref: str, hyp: str) -> float:
    ref_words = [w for w in re.sub(r'[^\w\s]', '', ref.lower()).split() if w]
    hyp_words = [w for w in re.sub(r'[^\w\s]', '', hyp.lower()).split() if w]
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dist = levenshtein_distance(ref_words, hyp_words)
    return round(dist / len(ref_words), 4)


def compute_cer(ref: str, hyp: str) -> float:
    ref_chars = list(re.sub(r'[^\w]', '', ref.lower()))
    hyp_chars = list(re.sub(r'[^\w]', '', hyp.lower()))
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    dist = levenshtein_distance(ref_chars, hyp_chars)
    return round(dist / len(ref_chars), 4)


def compute_spelling_consistency(hyp: str) -> float:
    """
    Checks the proportion of recognized words present in the canonical spelling table
    that adhere strictly to their canonical Roman Hinglish form.
    """
    words = [w for w in re.sub(r'[^\w\s]', '', hyp.lower()).split() if w]
    if not words:
        return 1.0
    
    total_candidates = 0
    canonical_matches = 0

    for w in words:
        if w in CANONICAL_SPELLINGS:
            total_candidates += 1
            if CANONICAL_SPELLINGS[w] == w:
                canonical_matches += 1

    if total_candidates == 0:
        return 1.0
    return round(canonical_matches / total_candidates, 4)


def compute_english_preservation(ref: str, hyp: str) -> float:
    """
    Checks what percentage of English technical/creator words from reference
    are preserved as valid Latin English words in the hypothesis.
    """
    ref_words = [w for w in re.sub(r'[^\w\s]', '', ref.lower()).split() if w]
    hyp_words = set([w for w in re.sub(r'[^\w\s]', '', hyp.lower()).split() if w])

    eng_in_ref = [w for w in ref_words if w in ENGLISH_PRESERVED_WORDS]
    if not eng_in_ref:
        return 1.0

    preserved = sum(1 for w in eng_in_ref if w in hyp_words)
    return round(preserved / len(eng_in_ref), 4)


def run_evaluation(model_name: str, use_spelling_layer: bool) -> Dict[str, Any]:
    with open(REFERENCES_FILE, "r", encoding="utf-8") as f:
        references = json.load(f)

    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    engine = HinglishEngine() if use_spelling_layer else None

    clip_results = []
    total_ref_words = 0
    total_word_errors = 0
    total_ref_chars = 0
    total_char_errors = 0
    spelling_scores = []
    eng_preservations = []

    for item in references:
        fname = item["clip"]
        ref_text = item["transcript"]
        category = item.get("category", "clean")
        fpath = os.path.join(CLIPS_DIR, fname)

        if not os.path.exists(fpath):
            continue

        audio = load_audio_numpy(fpath)
        segments, _ = model.transcribe(audio, language="hi", word_timestamps=True)

        raw_words = []
        for s in segments:
            for w in s.words:
                raw_words.append({
                    "text": w.word.strip(),
                    "start": round(float(w.start), 3),
                    "end": round(float(w.end), 3),
                    "type": "word"
                })

        if use_spelling_layer and engine:
            processed = engine.process_words(raw_words, script_mode="roman")
            hyp_text = " ".join([w["text"] for w in processed if w.get("type") == "word"])
        else:
            # Pure whisper transliteration or raw output
            hyp_text = " ".join([w["text"] for w in raw_words])

        wer = compute_wer(ref_text, hyp_text)
        cer = compute_cer(ref_text, hyp_text)
        sc = compute_spelling_consistency(hyp_text)
        ep = compute_english_preservation(ref_text, hyp_text)

        clip_results.append({
            "clip": fname,
            "category": category,
            "reference": ref_text,
            "hypothesis": hyp_text,
            "wer": wer,
            "cer": cer,
            "spelling_consistency": sc,
            "english_preservation": ep
        })

        spelling_scores.append(sc)
        eng_preservations.append(ep)

    avg_wer = round(sum(c["wer"] for c in clip_results) / len(clip_results), 4) if clip_results else 0.0
    avg_cer = round(sum(c["cer"] for c in clip_results) / len(clip_results), 4) if clip_results else 0.0
    avg_sc = round(sum(spelling_scores) / len(spelling_scores), 4) if spelling_scores else 0.0
    avg_ep = round(sum(eng_preservations) / len(eng_preservations), 4) if eng_preservations else 0.0

    return {
        "model": model_name,
        "use_spelling_layer": use_spelling_layer,
        "avg_wer": avg_wer,
        "avg_cer": avg_cer,
        "avg_spelling_consistency": avg_sc,
        "avg_english_preservation": avg_ep,
        "clips": clip_results
    }
