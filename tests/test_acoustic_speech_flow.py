"""
Unit tests for Acoustic Speech Flow Alignment and Irregular Speech Rate Adaptation.
Validates non-linear speech flow tracking, monotonicity, and phonetic weighting.
"""

import os
import numpy as np
import pytest
from src.asr.audio_utils import compute_loudness_curve, align_words_to_acoustic_flow


def test_align_words_to_acoustic_flow_monotonicity_and_bounds():
    # Synthetic loudness curve with an irregular burst (fast words in middle)
    loudness = np.array([0.01]*50 + [0.15]*100 + [0.02]*50 + [0.25]*100, dtype=np.float32)
    words = ["So", "hi", "guys,", "this", "video", "is", "basically"]
    
    tokens = align_words_to_acoustic_flow(
        seg_start=0.0,
        seg_end=3.0,
        words=words,
        loudness=loudness,
        hop_sec=0.010,
        min_word_dur=0.14
    )
    
    assert len(tokens) == len(words)
    assert tokens[0]["start"] == 0.0
    assert tokens[-1]["end"] == 3.0
    
    for i in range(len(tokens)):
        t = tokens[i]
        assert t["end"] > t["start"], f"Word {t['text']} has invalid duration"
        assert (t["end"] - t["start"]) >= 0.139, f"Word {t['text']} below minimum floor"
        if i > 0:
            assert t["start"] >= tokens[i-1]["start"], "Tokens must be strictly non-decreasing"


def test_speech_flow_adapts_to_slow_and_fast_regions():
    # 2-word utterance: word 1 is in a high-energy elongated vowel region, word 2 is in a short burst
    # 200 frames total (2.0s). First 150 frames has high energy, last 50 frames has lower energy
    loudness = np.array([0.20]*150 + [0.05]*50, dtype=np.float32)
    words = ["longword", "short"]
    
    tokens = align_words_to_acoustic_flow(
        seg_start=10.0,
        seg_end=12.0,
        words=words,
        loudness=loudness,
        hop_sec=0.010
    )
    
    assert len(tokens) == 2
    dur1 = tokens[0]["end"] - tokens[0]["start"]
    dur2 = tokens[1]["end"] - tokens[1]["start"]
    # Word 1 should receive substantially more time due to acoustic flow
    assert dur1 > dur2
    assert tokens[0]["start"] == 10.0
    assert tokens[1]["end"] == 12.0
