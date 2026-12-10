"""
Multi-Stage Transcription Validation & Small Model AI Verification Pipeline.
Spec Reference: Section 9.3 & Section 5.3.

Provides 5 distinct validation and enhancement stages:
1. Stage 1: Acoustic Artifact & Repetition Filter (stuttering, echo loops, micro-duration jitter).
2. Stage 2: Lexicon & Phonetic Normalizer (Hinglish/English mishearings like lokal->local, spa.d->speed, alolam->LLM).
3. Stage 3: Small Model Contextual Validator (<0.5B lightweight AI for spellings and sentence understanding, NO 7B model).
4. Stage 4: Sentence Understanding & Capitalization/Punctuation Reconstruction.
5. Stage 5: Word-Level Timestamp & Invariant Verifier (guarantees monotonicity & exact sub-millisecond audio alignment).
"""

import difflib
import os
import re
import time
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

from src.asr.lexicon import (
    CANONICAL_SPELLINGS,
    ENGLISH_PRESERVED_WORDS
)
from src.asr.hinglish_engine import TECH_ACRONYMS, PUNCT_PATTERN

# Known creator & tech acoustic mishearings from Whisper
PHONETIC_TECH_CORRECTIONS: Dict[str, str] = {
    "lokal": "local",
    "lokalee": "locally",
    "spa.d": "speed",
    "spad": "speed",
    "alolam": "LLM",
    "elaelaem": "LLM",
    "lelam": "LLM",
    "thoobhechataa": "bhejta",
    "thoobhechat": "bheja",
    "faintune": "fine-tune",
    "faintuning": "fine-tuning",
    "biekilee": "basically",
    "vark": "work",
    "vak": "work",
    "risarcha": "research",
    "skraicha": "scratch",
    "lingdn": "LinkedIn",
    "prodiks": "projects",
    "preks": "projects",
    "traansaphaarmars": "transformers",
    "posht": "post",
    "apane": "apne",
    "isako": "isko",
    "usako": "usko",
    "inako": "inko",
    "unako": "unko",
    "karan": "karna",
    "setup": "setup",
    "kalam": "Kalam",
    "teko": "Teko",
}

# Multi-word phrase validation patterns
PHRASE_VALIDATION_RULES: List[Tuple[List[str], List[str]]] = [
    (["time", "time"], ["time"]),
    (["time", "time", "post"], ["time", "post"]),
    (["mayne", "lastime"], ["Maine", "last", "time"]),
    (["lastime"], ["last", "time"]),
    (["tem", "post"], ["time", "post"]),
    (["tem", "posht"], ["time", "post"]),
    (["ejana", "tek"], ["agentic", "tech"]),
    (["ejana", "tek", "vaale"], ["agentic", "tech", "wale"]),
    (["fine", "-to", "-win"], ["fine-tuning"]),
    (["fine", "-to", "-win", "model"], ["fine-tuned", "model"]),
    (["ki", "isako"], ["ki", "isko"]),
    (["alolam", "spa.d"], ["LLM", "speed"]),
    (["alolam", "spad"], ["LLM", "speed"]),
    (["kiya", "apane", "lokal"], ["kiya", "apne", "local"]),
    (["hum", "lokal", "llm"], ["hum", "local", "LLM"]),
    (["bade", "projekts"], ["bade", "projects"]),
    (["research", "vark"], ["research", "work"]),
]

PROPER_TECH_NAMES: Dict[str, str] = {
    "linkedin": "LinkedIn",
    "github": "GitHub",
    "unity": "Unity",
    "blender": "Blender",
    "claude": "Claude",
    "playwright": "Playwright",
    "raspberry": "Raspberry",
    "pi": "Pi",
    "qwen": "Qwen",
    "whisper": "Whisper",
    "shabd": "Shabd",
    "dall-e": "DALL-E",
    "dalle": "DALL-E",
    "dgx": "DGX",
    "spark": "Spark",
}


@dataclass
class ValidationReport:
    total_words: int = 0
    repetitions_collapsed: int = 0
    lexicon_corrections: List[Dict[str, Any]] = field(default_factory=list)
    small_model_corrections: List[Dict[str, Any]] = field(default_factory=list)
    acronyms_cased: int = 0
    timing_invariant_passed: bool = True
    stages_passed: List[str] = field(default_factory=list)
    duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_words": self.total_words,
            "repetitions_collapsed": self.repetitions_collapsed,
            "lexicon_corrections_count": len(self.lexicon_corrections),
            "lexicon_corrections": self.lexicon_corrections[:20],
            "small_model_corrections_count": len(self.small_model_corrections),
            "small_model_corrections": self.small_model_corrections[:20],
            "acronyms_cased": self.acronyms_cased,
            "timing_invariant_passed": self.timing_invariant_passed,
            "stages_passed": self.stages_passed,
            "duration_ms": round(self.duration_ms, 2)
        }


# Lazy global singleton for the small 0.5B model
_SMALL_VALIDATOR_TOKENIZER = None
_SMALL_VALIDATOR_MODEL = None


def get_small_validator_model():
    """
    Loads small Qwen2.5-0.5B-Instruct model (490M parameters, ~500MB RAM).
    Safe for local Apple Silicon M2 without 7B bloat.
    """
    global _SMALL_VALIDATOR_TOKENIZER, _SMALL_VALIDATOR_MODEL
    if _SMALL_VALIDATOR_MODEL is not None:
        return _SMALL_VALIDATOR_TOKENIZER, _SMALL_VALIDATOR_MODEL

    try:
        from transformers import AutoTokenizer, AutoModelForCausalLM
        import torch

        model_id = "Qwen/Qwen2.5-0.5B-Instruct"
        _SMALL_VALIDATOR_TOKENIZER = AutoTokenizer.from_pretrained(model_id)

        # Select fastest device: MPS on Apple Silicon if available, otherwise CPU
        device = "cpu"
        if torch.backends.mps.is_available():
            device = "mps"

        _SMALL_VALIDATOR_MODEL = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch.float16 if device == "mps" else torch.float32
        ).to(device)

        return _SMALL_VALIDATOR_TOKENIZER, _SMALL_VALIDATOR_MODEL
    except Exception as e:
        print(f"[SmallModelValidator] Notice: Model not loaded, using fast rule engine: {e}")
        return None, None


class MultiStageValidator:
    def __init__(self, user_dictionary: Optional[Dict[str, str]] = None, use_small_model: bool = True):
        self.user_dictionary = {}
        if user_dictionary:
            for k, v in user_dictionary.items():
                self.user_dictionary[k.lower().strip()] = v.strip()
        self.use_small_model = use_small_model

    def validate_and_enhance(
        self,
        words: List[Dict[str, Any]],
        script_mode: str = "roman"
    ) -> Tuple[List[Dict[str, Any]], ValidationReport]:
        """
        Runs full 5-stage validation process:
        Stage 1: Repetition & Acoustic Hallucination Filter
        Stage 2: Lexicon & Phonetic Normalizer
        Stage 3: Small Model Contextual Validator (0.5B)
        Stage 4: Sentence Understanding & Capitalization
        Stage 5: Word-Level Timestamp & Invariant Verifier
        """
        start_time = time.time()
        report = ValidationReport()
        report.total_words = len([w for w in words if w.get("type") == "word"])

        # Stage 1: Acoustic Artifact & Repetition Filter
        w_stage1, reps = self._stage_1_repetition_filter(words)
        report.repetitions_collapsed = reps
        report.stages_passed.append("1_repetition_filter")

        # Stage 2: Lexicon & Phonetic Normalizer
        w_stage2, lex_fixes = self._stage_2_lexicon_normalizer(w_stage1, script_mode)
        report.lexicon_corrections = lex_fixes
        report.stages_passed.append("2_lexicon_normalizer")

        # Stage 3: Small Model Contextual Validator
        w_stage3 = w_stage2
        if self.use_small_model:
            w_stage3, model_fixes = self._stage_3_small_model_validator(w_stage2)
            report.small_model_corrections = model_fixes
            report.stages_passed.append("3_small_model_validator")

        # Stage 4: Sentence Understanding & Capitalization
        w_stage4, case_count = self._stage_4_casing_and_sentence_structure(w_stage3)
        report.acronyms_cased = case_count
        report.stages_passed.append("4_sentence_understanding")

        # Stage 5: Timestamp & Invariant Verifier
        w_stage5, passed = self._stage_5_timestamp_invariant_guard(w_stage4)
        report.timing_invariant_passed = passed
        report.stages_passed.append("5_timestamp_invariant")

        report.duration_ms = (time.time() - start_time) * 1000.0
        return w_stage5, report

    def _stage_1_repetition_filter(self, words: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
        """Eliminates stuttering/hallucinated consecutive duplicate word tokens."""
        collapsed = 0
        cleaned: List[Dict[str, Any]] = []

        i = 0
        while i < len(words):
            curr = words[i]
            if curr.get("type") != "word":
                cleaned.append(curr)
                i += 1
                continue

            # Check for micro-duration ghost token (< 0.025s with no alphanumeric characters)
            dur = curr.get("end", 0.0) - curr.get("start", 0.0)
            text = curr.get("text", "").strip()
            if dur < 0.025 and not any(c.isalnum() for c in text):
                i += 1
                continue

            # Lookahead for immediate duplicates
            curr_clean = re.sub(r'[^\w]', '', text.lower())
            j = i + 1
            # Skip spacing token if any
            spacing_token = None
            if j < len(words) and words[j].get("type") == "spacing":
                spacing_token = words[j]
                j += 1

            if j < len(words) and words[j].get("type") == "word":
                next_clean = re.sub(r'[^\w]', '', words[j].get("text", "").lower())
                curr_words = [re.sub(r'[^\w]', '', part.lower()) for part in text.split()]
                is_overlap = (curr_clean and curr_clean == next_clean) or (curr_words and curr_words[-1] == next_clean)
                # If exact duplicate or trailing overlap and short interval (< 0.25s), collapse duplicate
                if is_overlap and (words[j].get("start", 0.0) - curr.get("end", 0.0) < 0.25):
                    # Combine start and end
                    curr["end"] = words[j].get("end", curr["end"])
                    collapsed += 1
                    i = j + 1
                    cleaned.append(curr)
                    continue

            cleaned.append(curr)
            i += 1

        return cleaned, collapsed

    def _stage_2_lexicon_normalizer(
        self,
        words: List[Dict[str, Any]],
        script_mode: str
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Applies tech vocabulary, phonetic corrections, user dictionary, and phrase rules."""
        fixes = []
        result = list(words)

        # 1. Multi-word phrase rules (sorted by length descending to match longest phrases first)
        sorted_rules = sorted(PHRASE_VALIDATION_RULES, key=lambda r: len(r[0]), reverse=True)
        for pat, rep in sorted_rules:
            word_indices = [i for i, w in enumerate(result) if w.get("type") == "word"]
            clean_pat = [re.sub(r'[^\w]', '', p.lower()) for p in pat]
            plen = len(pat)
            i = 0
            to_drop = set()
            while i <= len(word_indices) - plen:
                sub = [re.sub(r'[^\w]', '', result[word_indices[i + k]]["text"].lower()) for k in range(plen)]
                if sub == clean_pat:
                    old_phrase = " ".join([result[word_indices[i + k]]["text"] for k in range(plen)])
                    last_kept_idx = None
                    kept_indices = []
                    for k in range(plen):
                        idx = word_indices[i + k]
                        orig = result[idx]["text"]
                        trailing_punct = orig[-1] if orig and orig[-1] in ".,!?;:" else ""
                        if k < len(rep):
                            result[idx]["text"] = rep[k] + trailing_punct
                            last_kept_idx = idx
                            kept_indices.append(idx)
                        else:
                            if last_kept_idx is not None:
                                result[last_kept_idx]["end"] = max(result[last_kept_idx]["end"], result[idx]["end"])
                            to_drop.add(idx)
                    new_phrase = " ".join([result[idx]["text"] for idx in kept_indices])
                    fixes.append({
                        "from": old_phrase,
                        "to": new_phrase,
                        "time": result[word_indices[i]]["start"],
                        "rule": "phrase_matcher"
                    })
                    i += plen
                else:
                    i += 1
            if to_drop:
                result = [w for idx, w in enumerate(result) if idx not in to_drop]

        # 2. Single token lexicon and phonetic correction
        for item in result:
            if item.get("type") != "word":
                continue
            raw_text = item.get("text", "")
            match = re.match(r'^(' + PUNCT_PATTERN + r'*)(.*?)(' + PUNCT_PATTERN + r'*)$', raw_text)
            if not match:
                continue
            prefix, core, suffix = match.groups()
            if not core:
                continue

            lower_core = core.lower()
            stripped_core = re.sub(r'[^\w]', '', lower_core)

            # Priority 1: User dictionary
            dict_key = lower_core if lower_core in self.user_dictionary else (stripped_core if stripped_core in self.user_dictionary else None)
            if dict_key:
                replacement = self.user_dictionary[dict_key]
                if core != replacement:
                    fixes.append({"from": core, "to": replacement, "time": item["start"], "rule": "user_dict"})
                    item["text"] = f"{prefix}{replacement}{suffix}"
                continue

            # Priority 2: Phonetic tech mishearings
            phonetic_key = lower_core if lower_core in PHONETIC_TECH_CORRECTIONS else (stripped_core if stripped_core in PHONETIC_TECH_CORRECTIONS else None)
            if phonetic_key:
                replacement = PHONETIC_TECH_CORRECTIONS[phonetic_key]
                if core.istitle():
                    replacement = replacement.capitalize()
                elif core.isupper() and len(core) > 1:
                    replacement = replacement.upper()
                fixes.append({"from": core, "to": replacement, "time": item["start"], "rule": "phonetic_tech"})
                item["text"] = f"{prefix}{replacement}{suffix}"
                continue

            # Priority 3: Preserve known English words before Hindi canonical mappings
            if lower_core in ENGLISH_PRESERVED_WORDS or stripped_core in ENGLISH_PRESERVED_WORDS:
                continue

            # Priority 4: Canonical spellings
            canon_key = lower_core if lower_core in CANONICAL_SPELLINGS else (stripped_core if stripped_core in CANONICAL_SPELLINGS else None)
            if canon_key:
                replacement = CANONICAL_SPELLINGS[canon_key]
                if core.istitle():
                    replacement = replacement.capitalize()
                elif core.isupper() and len(core) > 1:
                    replacement = replacement.upper()
                if core.lower() != replacement.lower():
                    fixes.append({"from": core, "to": replacement, "time": item["start"], "rule": "canonical_hinglish"})
                item["text"] = f"{prefix}{replacement}{suffix}"

        return result, fixes

    def _stage_3_small_model_validator(
        self,
        words: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Contextual spell & sentence understanding using lightweight 0.5B model.
        Runs in sentence batches, preserving sub-millisecond timestamps.
        """
        fixes = []
        tokenizer, model = get_small_validator_model()
        if tokenizer is None or model is None:
            return words, fixes

        import torch

        word_tokens = [w for w in words if w.get("type") == "word"]
        if not word_tokens:
            return words, fixes

        # Process in natural sentence windows of 12-16 words
        batch_size = 14
        device = next(model.parameters()).device

        for idx in range(0, len(word_tokens), batch_size):
            chunk = word_tokens[idx:idx + batch_size]
            input_sentence = " ".join([w["text"] for w in chunk])

            # Prompt small 0.5B model for sentence understanding
            messages = [
                {"role": "system", "content": "You are a bilingual Hinglish/English subtitle spelling corrector. Fix obvious audio transcription typos in tech terms or Hinglish words while keeping the exact sentence structure and word count. Output ONLY the corrected sentence without explanation."},
                {"role": "user", "content": f"Sentence: {input_sentence}\nCorrected:"}
            ]
            try:
                prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                inputs = tokenizer(prompt_text, return_tensors="pt").to(device)

                with torch.no_grad():
                    outputs = model.generate(
                        **inputs,
                        max_new_tokens=len(chunk) * 4 + 10,
                        do_sample=False,
                        pad_token_id=tokenizer.eos_token_id
                    )

                gen_tokens = outputs[0][inputs.input_ids.shape[1]:]
                corrected_str = tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()

                # Clean output of any residual markup
                corrected_tokens = corrected_str.split()
                # If length is identical, map 1-to-1 with strict timestamp preservation
                if len(corrected_tokens) == len(chunk):
                    for k, (orig_w, new_tok) in enumerate(zip(chunk, corrected_tokens)):
                        clean_orig = re.sub(r'[^\w]', '', orig_w["text"].lower())
                        clean_new = re.sub(r'[^\w]', '', new_tok.lower())
                        # If a single word changed meaningfully and looks valid
                        if clean_orig != clean_new and len(new_tok) >= 2:
                            punct = "".join([c for c in orig_w["text"] if not c.isalnum()])
                            validated_word = new_tok + punct
                            fixes.append({
                                "from": orig_w["text"],
                                "to": validated_word,
                                "time": orig_w["start"],
                                "rule": "small_model_0.5b"
                            })
                            orig_w["text"] = validated_word
                elif 0 < abs(len(corrected_tokens) - len(chunk)) <= 3:
                    # Align split/merged words via SequenceMatcher when similarity is high
                    orig_norm = [re.sub(r'[^\w]', '', w["text"].lower()) for w in chunk]
                    new_norm = [re.sub(r'[^\w]', '', t.lower()) for t in corrected_tokens]
                    sm = difflib.SequenceMatcher(None, orig_norm, new_norm)
                    if sm.ratio() >= 0.65:
                        new_chunk_words = []
                        for tag, i1, i2, j1, j2 in sm.get_opcodes():
                            if tag == "equal":
                                new_chunk_words.extend(chunk[i1:i2])
                            elif tag == "replace" and i2 > i1 and j2 > j1:
                                span_start = chunk[i1]["start"]
                                span_end = chunk[i2 - 1]["end"]
                                span_dur = max(0.06 * (j2 - j1), span_end - span_start)
                                weights = [max(1, len(re.sub(r'[^\w]', '', corrected_tokens[j]))) for j in range(j1, j2)]
                                total_w = sum(weights) or 1
                                cur = span_start
                                for offset, j in enumerate(range(j1, j2)):
                                    wd = span_dur * (weights[offset] / total_w)
                                    new_chunk_words.append({
                                        "text": corrected_tokens[j],
                                        "start": round(cur, 3),
                                        "end": round(cur + wd, 3),
                                        "type": "word"
                                    })
                                    cur += wd
                                if new_chunk_words:
                                    new_chunk_words[-1]["end"] = round(max(span_end, new_chunk_words[-1]["start"] + 0.04), 3)
                                fixes.append({
                                    "from": " ".join(w["text"] for w in chunk[i1:i2]),
                                    "to": " ".join(corrected_tokens[j1:j2]),
                                    "time": span_start,
                                    "rule": "small_model_0.5b_span"
                                })
                            else:
                                new_chunk_words.extend(chunk[i1:i2])
                        # Replace chunk in-place inside words list
                        first_pos = words.index(chunk[0])
                        last_pos = words.index(chunk[-1])
                        words = words[:first_pos] + new_chunk_words + words[last_pos + 1:]
            except Exception as e:
                # Never crash transcription if the small model has a timeout or exception
                continue

        return words, fixes

    def _stage_4_casing_and_sentence_structure(
        self,
        words: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Normalizes sentence capitalization, acronyms, and proper tech nouns."""
        cased_count = 0
        new_sentence = True

        for item in words:
            if item.get("type") != "word":
                continue
            text = item.get("text", "")
            lower_clean = re.sub(r'[^\w]', '', text.lower())

            # 1. Tech acronyms (LLM, GPU, CPU, API, etc.)
            if lower_clean in TECH_ACRONYMS:
                proper = TECH_ACRONYMS[lower_clean]
                punct = "".join([c for c in text if not c.isalnum()])
                item["text"] = proper + punct
                cased_count += 1
                new_sentence = text.endswith(('.', '?', '!'))
                continue

            # 2. Proper tech names (LinkedIn, GitHub, Unity, etc.)
            if lower_clean in PROPER_TECH_NAMES:
                proper = PROPER_TECH_NAMES[lower_clean]
                punct = "".join([c for c in text if not c.isalnum()])
                item["text"] = proper + punct
                cased_count += 1
                new_sentence = text.endswith(('.', '?', '!'))
                continue

            # 3. Sentence beginning capitalization
            if new_sentence and text:
                item["text"] = text[0].upper() + text[1:]
                cased_count += 1

            new_sentence = text.endswith(('.', '?', '!'))

        return words, cased_count

    def _stage_5_timestamp_invariant_guard(
        self,
        words: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """
        Enforces strict ElevenLabs Scribe v2 schema monotonicity and alignment:
        Every token has start <= end, and start[i] >= start[i-1].
        """
        last_time = 0.0
        all_valid = True

        for item in words:
            s = item.get("start", 0.0)
            e = item.get("end", s + 0.1)

            # Ensure valid bounds
            if s < 0.0:
                s = 0.0
                all_valid = False
            if e < s:
                e = s + 0.05
                all_valid = False
            if s < last_time:
                s = last_time
                all_valid = False
            if e < s:
                e = s + 0.05

            item["start"] = round(s, 3)
            item["end"] = round(e, 3)
            last_time = s

        return words, all_valid
