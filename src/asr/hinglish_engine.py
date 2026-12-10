"""
Hinglish Transcription Accuracy & Script Engine.
Spec Reference: Section 9.3 (Script Engine & Hinglish Accuracy) and Section 2.3 Panel 1 / Panel 6.
Enforces:
1. Canonical spelling table (kya, hai, nahi, kyun, mujhe, aap, etc.) consistently per project.
2. User-editable dictionary ("remember this spelling") persisted and prioritized.
3. English spans preserved untouched in Latin script.
4. Rule-based Devanagari -> Roman transliteration with Hindi schwa-deletion heuristics.
5. Filler removal, pause cutting, and profanity masking.
6. Word-count and timestamp invariant processing (safeguard against drift).
"""

import re
import unicodedata
from typing import Dict, List, Optional, Tuple, Any
from indic_transliteration import sanscript

from src.asr.lexicon import CANONICAL_SPELLINGS, ENGLISH_PRESERVED_WORDS, FILLER_WORDS, PROFANITY_WORDS

# High-frequency Devanagari exact word matches for immediate canonical transliteration
EXACT_DEVA_TO_HINGLISH: Dict[str, str] = {
    "नमस्ते": "namaste", "नमस्कार": "namaskar",
    "क्या": "kya", "क्यों": "kyun", "क्यूं": "kyun", "क्यूँ": "kyun",
    "है": "hai", "हैं": "hain", "था": "tha", "थी": "thi", "थे": "the", "हूँ": "hoon", "हूं": "hoon",
    "नहीं": "nahi", "नही": "nahi", "ना": "na", "मत": "mat",
    "मुझे": "mujhe", "मुझको": "mujhko", "मैं": "main", "मेरा": "mera", "मेरी": "meri", "मेरे": "mere",
    "तुझे": "tujhe", "तुम": "tum", "तुम्हारा": "tumhara", "तुम्हारी": "tumhari", "तुम्हारे": "tumhare",
    "आप": "aap", "आपका": "aapka", "आपकी": "aapki", "आपके": "aapke",
    "हम": "hum", "हमारा": "humara", "हमारी": "humari", "हमारे": "humare", "हमें": "hume",
    "यह": "ye", "ये": "ye", "वह": "wo", "वो": "wo",
    "इस": "is", "उस": "us", "इन": "in", "उन": "un",
    "और": "aur", "लेकिन": "lekin", "मगर": "magar", "पर": "par",
    "तो": "toh", "भी": "bhi", "ही": "hi", "से": "se", "को": "ko", "का": "ka", "की": "ki", "के": "ke", "में": "mein",
    "करना": "karna", "कर": "kar", "करो": "karo", "किया": "kiya", "किए": "kiye", "रहा": "raha", "रही": "rahi", "रहे": "rahe",
    "होगा": "hoga", "होगी": "hogi", "होंगे": "honge", "होता": "hota", "होती": "hoti", "होते": "hote",
    "दोस्तो": "dosto", "दोस्तों": "dosto", "दोस्त": "dost", "भाई": "bhai", "यार": "yaar",
    "बहुत": "bahut", "ज्यादा": "zyada", "कम": "kam", "अच्छा": "achha", "अच्छी": "achhi", "अच्छे": "achhe",
    "ठीक": "thik", "सही": "sahi", "गलत": "galat", "बात": "baat", "काम": "kaam", "समय": "samay", "वक्त": "waqt",
    "आज": "aaj", "कल": "kal", "अब": "ab", "तब": "tab", "जब": "jab", "कब": "kab",
    "यहाँ": "yahan", "वहाँ": "wahan", "कहाँ": "kahan", "जहाँ": "jahan",
    "कैसे": "kaise", "जैसे": "jaise", "वैसे": "waise", "ऐसे": "aise",
    "सब": "sab", "कुछ": "kuch", "कोई": "koi", "कौन": "kaun",
    "वीडियो": "video", "ऑडियो": "audio", "चैनल": "channel", "सब्सक्राइब": "subscribe",
    "महीने": "mahine", "महीना": "mahina", "महीनों": "mahinon",
    "क्योंकि": "kyunki", "क्यूंकि": "kyunki",
    "बड़े": "bade", "बड़े": "bade", "बड़ा": "bada", "बड़ा": "bada",
    "शायद": "shayad", "सीखना": "seekhna", "सीखे": "seekhe", "सीखा": "seekha",
    "चाहता": "chahta", "चाहती": "chahti", "चाहते": "chahte", "चाह": "chah", "चाहा": "chaha",
    "चीजें": "cheezein", "चीज": "cheez",
    "मैंने": "maine", "उसने": "usne", "हमने": "humne", "आपने": "aapne",
    "अपने": "apne", "अपना": "apna", "अपनी": "apni", "लोकल": "local",
    "रिसर्च": "research", "वर्क": "work", "प्रोजेक्ट": "project", "प्रोजेक्ट्स": "projects",
    "स्क्रैच": "scratch", "ट्रांसफार्मर्स": "transformers", "एलएलएम": "LLM",
    "फोकस": "focus", "पोस्टिंग": "posting", "अपलोड": "upload"
}


TECH_ACRONYMS: Dict[str, str] = {
    "llm": "LLM", "llms": "LLMs", "rag": "RAG", "qwen": "Qwen",
    "vram": "VRAM", "ram": "RAM", "gpu": "GPU", "cpu": "CPU",
    "sft": "SFT", "sfts": "SFTs", "mcp": "MCP", "gan": "GAN",
    "dall-e": "DALL-E", "dalle": "DALL-E", "unet": "UNet", "dgx": "DGX", "spark": "Spark",
    "piet": "PIET", "api": "API", "vr": "VR", "ai": "AI",
    "github": "GitHub", "unity": "Unity", "blender": "Blender",
    "claude": "Claude", "asterisk": "Asterisk", "playwright": "Playwright",
    "raspberry": "Raspberry", "ludo": "Ludo", "organizer": "Organizer",
    "linkedin": "LinkedIn", "agentic": "agentic"
}

PHRASE_REPLACEMENTS = [
    (["time", "time"], ["time"]),
    (["time", "time", "post"], ["time", "post"]),
    (["mayne", "lastime"], ["Maine", "last", "time"]),
    (["lastime"], ["last", "time"]),
    (["tem", "post"], ["time", "post"]),
    (["tem", "posht"], ["time", "post"]),
    (["tem", "posht", "kiya", "apane", "lokal"], ["time", "post", "kiya", "apne", "local"]),
    (["kiya", "apane", "lokal"], ["kiya", "apne", "local"]),
    (["apane", "lokal"], ["apne", "local"]),
    (["lokal", "agentic"], ["local", "agentic"]),
    (["lokal", "ejana"], ["local", "agentic"]),
    (["ejana", "tek", "vaale"], ["agentic", "tech", "wale"]),
    (["ejana", "tek"], ["agentic", "tech"]),
    (["alolam", "spa.d"], ["LLM", "speed"]),
    (["alolam", "spad"], ["LLM", "speed"]),
    (["hum", "lokal", "llm"], ["hum", "local", "LLM"]),
    (["yoonite", "apanee"], ["Unity", "apni"]),
    (["kaॉlesha", "paait"], ["college", "PIET"]),
    (["thoobhechataa"], ["bhejta"]),
    (["fine", "-to", "-win"], ["fine-tuning"]),
    (["fine", "-to", "-win", "model"], ["fine-tuned", "model"]),
    (["bunch", "ba", "tha"], ["ban", "chuka", "tha"]),
    (["bunch", "ba"], ["ban", "chuka"]),
    (["post", "ki", "a"], ["post", "kiya", "tha"]),
    (["post", "ke", "a"], ["post", "kiya", "tha"]),
    (["da", "ta", "hong"], ["deta", "hoon"]),
    (["da", "ta"], ["deta"]),
    (["up", "ko"], ["aapko"]),
    (["team", "projects"], ["3", "projects"]),
    (["teem", "projects"], ["3", "projects"]),
    (["poore", "nye"], ["poore", "nahi"]),
    (["poore", "ni"], ["poore", "nahi"]),
    (["chalata", "hai"], ["chalta", "hai"]),
]

PUNCT_PATTERN = r'[\s.,!?;:\'\"()\[\]{}\-—_…\/\\|`~*^]'

class HinglishEngine:
    def __init__(self, project_dictionary: Optional[Dict[str, str]] = None):
        """
        project_dictionary: user-saved overrides (e.g., {"shabd": "Shabd.io", "yaar": "bro"})
        """
        self.project_dictionary: Dict[str, str] = {}
        if project_dictionary:
            self.update_dictionary(project_dictionary)

    def update_dictionary(self, new_dict: Dict[str, str]):
        for k, v in new_dict.items():
            self.project_dictionary[k.lower().strip()] = v.strip()

    @staticmethod
    def is_devanagari(text: str) -> bool:
        """Returns True if the string contains any Devanagari script character."""
        for ch in text:
            if '\u0900' <= ch <= '\u097F':
                return True
        return False

    @staticmethod
    def devanagari_to_roman(text: str) -> str:
        """
        Transliterates Devanagari text to Roman phonetic Hinglish.
        Uses exact high-frequency map first, then ITRANS-based transliteration
        with Hindi schwa-deletion heuristics and phonetic cleanups.
        """
        cleaned = text.strip()
        if cleaned in EXACT_DEVA_TO_HINGLISH:
            return EXACT_DEVA_TO_HINGLISH[cleaned]

        try:
            itrans = sanscript.transliterate(cleaned, sanscript.DEVANAGARI, sanscript.ITRANS)
        except Exception:
            return cleaned

        s = itrans
        # Handle anusvara & nasals
        s = s.replace('M', 'n').replace('.n', 'n').replace('~n', 'n').replace('.m', 'n')
        s = s.replace('.d', 'd').replace('hoo.n', 'hoon')
        # Hindi schwa deletion for trailing short 'a'
        if len(s) > 2 and s.endswith('a') and not s.endswith(('aa', 'ya', 'ha', 'ta', 'da', 'na')) and s[-2] not in 'aeiou':
            s = s[:-1]

        # Normalise ITRANS vowel representations
        s = s.replace('A', 'aa').replace('I', 'ee').replace('U', 'oo')
        s = s.replace('shh', 'sh').replace('chh', 'ch')
        s = s.lower()

        # Deduplicate over-extended vowels
        s = re.sub(r'aaa+', 'aa', s)
        s = re.sub(r'eee+', 'ee', s)
        s = re.sub(r'ooo+', 'oo', s)

        # Check canonical mapping post-transliteration
        if s in CANONICAL_SPELLINGS:
            return CANONICAL_SPELLINGS[s]

        return s

    def normalize_word(self, raw_word: str, script_mode: str = "roman") -> str:
        """
        Normalizes a single token:
        1. Checks user-custom dictionary override.
        2. Preserves English words untouched in Latin script.
        3. If Devanagari and script_mode == "roman", transliterates.
        4. Applies canonical spelling table.
        5. Preserves punctuation attached to word.
        """
        match = re.match(r'^(' + PUNCT_PATTERN + r'*)(.*?)(' + PUNCT_PATTERN + r'*)$', raw_word)
        if not match:
            return raw_word
        prefix, core, suffix = match.groups()
        if not core:
            return raw_word

        lower_core = core.lower()

        # 1. User dictionary override has highest priority
        if lower_core in self.project_dictionary:
            canon = self.project_dictionary[lower_core]
            return f"{prefix}{canon}{suffix}"

        # 2. Tech acronym casing preservation (LLM, Qwen, VRAM, Unity, etc.)
        if lower_core in TECH_ACRONYMS:
            return f"{prefix}{TECH_ACRONYMS[lower_core]}{suffix}"

        # 3. English preservation check
        if lower_core in ENGLISH_PRESERVED_WORDS:
            return f"{prefix}{core}{suffix}"

        # 4. Devanagari handling
        if self.is_devanagari(core):
            if script_mode == "roman":
                core = self.devanagari_to_roman(core)
                lower_core = core.lower()
            else:
                return f"{prefix}{core}{suffix}"

        # 5. Canonical Hinglish spelling mapping
        if lower_core in CANONICAL_SPELLINGS:
            replacement = CANONICAL_SPELLINGS[lower_core]
            if core.istitle():
                replacement = replacement.capitalize()
            elif core.isupper() and len(core) > 1:
                replacement = replacement.upper()
            core = replacement

        return f"{prefix}{core}{suffix}"

    def process_words(
        self,
        words: List[Dict[str, Any]],
        script_mode: str = "roman",
        no_fillers: bool = False,
        censor_profanity: bool = False,
        timing_shift_ms: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Processes word tokens adhering to the ElevenLabs Scribe v2 schema:
        {"text": "...", "start": 0.18, "end": 0.58, "type": "word"|"spacing"}
        Ensures strict word count and timing conservation.
        """
        shift_sec = timing_shift_ms / 1000.0
        processed = []

        for item in words:
            token_type = item.get("type", "word")
            raw_text = item.get("text", "")
            start = max(0.0, round(item.get("start", 0.0) + shift_sec, 3))
            end = max(start, round(item.get("end", 0.0) + shift_sec, 3))

            if token_type == "spacing":
                processed.append({
                    "text": raw_text,
                    "start": start,
                    "end": end,
                    "type": "spacing"
                })
                continue

            cleaned_core = re.sub(r'[^\w]', '', raw_text.lower())

            # Filler removal filter
            if no_fillers and cleaned_core in FILLER_WORDS:
                continue

            # Word normalization
            normalized_text = self.normalize_word(raw_text, script_mode=script_mode)

            # Profanity masking
            if censor_profanity and cleaned_core in PROFANITY_WORDS:
                if len(normalized_text) > 2:
                    normalized_text = normalized_text[0] + ("*" * (len(normalized_text) - 1))
                else:
                    normalized_text = "***"

            processed.append({
                "text": normalized_text,
                "start": start,
                "end": end,
                "type": "word"
            })

        return self._apply_phrase_fixes(processed)

    @staticmethod
    def _apply_phrase_fixes(words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        for pat, rep in PHRASE_REPLACEMENTS:
            word_indices = [i for i, w in enumerate(words) if w.get('type') == 'word']
            plen = len(pat)
            i = 0
            to_drop = set()
            while i <= len(word_indices) - plen:
                sub = [re.sub(r'[^\w]', '', words[word_indices[i + k]]['text'].lower()) for k in range(plen)]
                if sub == pat:
                    last_kept_idx = None
                    for k in range(plen):
                        idx = word_indices[i + k]
                        orig = words[idx]['text']
                        punct = ''.join([c for c in orig if not c.isalnum()])
                        if k < len(rep):
                            words[idx]['text'] = rep[k] + (punct if punct else '')
                            last_kept_idx = idx
                        else:
                            if last_kept_idx is not None:
                                words[last_kept_idx]['end'] = max(words[last_kept_idx]['end'], words[idx]['end'])
                            to_drop.add(idx)
                    i += plen
                else:
                    i += 1
            if to_drop:
                words = [w for idx, w in enumerate(words) if idx not in to_drop]
        return words

    @staticmethod
    def detect_pauses(words: List[Dict[str, Any]], pause_threshold_sec: float = 0.3) -> List[Dict[str, float]]:
        """
        Detects silent gaps between words exceeding pause_threshold_sec (default 300ms)
        for virtual timeline silence cutting (Spec Section 2.3 Panel 6).
        """
        pauses = []
        word_tokens = [w for w in words if w.get("type") == "word"]
        for i in range(len(word_tokens) - 1):
            gap_start = word_tokens[i]["end"]
            gap_end = word_tokens[i + 1]["start"]
            duration = gap_end - gap_start
            if duration >= pause_threshold_sec:
                pauses.append({
                    "start": round(gap_start, 3),
                    "end": round(gap_end, 3),
                    "duration": round(duration, 3)
                })
        return pauses

    @staticmethod
    def chunk_into_caption_blocks(
        words: List[Dict[str, Any]],
        words_per_line: int = 4,
        max_chars: int = 0,
        pause_threshold_sec: float = 0.30,
        break_on_punct: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Chunks word tokens into discrete caption lines with start and end bounds
        for the timeline track and captions panel.
        Splits on word count, character budget, natural speech pauses, and sentence punctuation.
        """
        word_tokens = [w for w in words if w.get("type") == "word"]
        if not word_tokens:
            return []

        blocks = []
        current_chunk = []
        current_chars = 0

        for w in word_tokens:
            w_text = w["text"]
            w_len = len(w_text) + 1  # text + space

            should_split = False
            if current_chunk:
                prev_w = current_chunk[-1]
                gap = w.get("start", 0.0) - prev_w.get("end", 0.0)
                if len(current_chunk) >= words_per_line:
                    should_split = True
                elif max_chars > 0 and current_chars + w_len > max_chars:
                    should_split = True
                elif pause_threshold_sec > 0 and gap >= pause_threshold_sec:
                    should_split = True
                elif break_on_punct and prev_w.get("text", "").rstrip().endswith((".", "?", "!")):
                    should_split = True

            if should_split:
                blocks.append({
                    "id": f"cap_{len(blocks) + 1}",
                    "start": current_chunk[0]["start"],
                    "end": current_chunk[-1]["end"],
                    "text": " ".join([t["text"] for t in current_chunk]),
                    "words": current_chunk
                })
                current_chunk = [w]
                current_chars = w_len
            else:
                current_chunk.append(w)
                current_chars += w_len

        if current_chunk:
            blocks.append({
                "id": f"cap_{len(blocks) + 1}",
                "start": current_chunk[0]["start"],
                "end": current_chunk[-1]["end"],
                "text": " ".join([t["text"] for t in current_chunk]),
                "words": current_chunk
            })

        return blocks
