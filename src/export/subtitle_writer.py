"""
Subtitle & Transcript Exporters (SRT, VTT, TXT).
Spec Reference: Section 2.4 (Export Formats) & Section 5.2 (Codecs & Encodings).
Fully local generation with sub-clip range support and exact timestamp formatting.
"""

from typing import List, Dict, Any, Optional


def format_srt_timestamp(seconds: float) -> str:
    """Formats float seconds into HH:MM:SS,mmm for SRT."""
    total_ms = int(round(seconds * 1000))
    hours = total_ms // 3600000
    total_ms %= 3600000
    minutes = total_ms // 60000
    total_ms %= 60000
    secs = total_ms // 1000
    ms = total_ms % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def format_vtt_timestamp(seconds: float) -> str:
    """Formats float seconds into HH:MM:SS.mmm for WebVTT."""
    total_ms = int(round(seconds * 1000))
    hours = total_ms // 3600000
    total_ms %= 3600000
    minutes = total_ms // 60000
    total_ms %= 60000
    secs = total_ms // 1000
    ms = total_ms % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def filter_blocks_by_range(
    blocks: List[Dict[str, Any]],
    range_from: float = 0.0,
    range_to: Optional[float] = None
) -> List[Dict[str, Any]]:
    filtered = []
    for b in blocks:
        start = b.get("start", 0.0)
        end = b.get("end", 0.0)
        if range_to is not None and start >= range_to:
            continue
        if end <= range_from:
            continue
        # Clamp start & end to range
        c_start = max(0.0, start - range_from)
        c_end = max(c_start + 0.1, end - range_from)
        if range_to is not None:
            c_end = min(c_end, range_to - range_from)

        shifted_words = []
        for w in b.get("words", []):
            w_start = w.get("start", start)
            w_end = w.get("end", end)
            shifted_words.append({
                **w,
                "start": round(max(0.0, w_start - range_from), 3),
                "end": round(max(0.0, w_end - range_from), 3)
            })

        filtered.append({
            **b,
            "start": round(c_start, 3),
            "end": round(c_end, 3),
            "words": shifted_words
        })
    return filtered


def generate_srt(
    caption_blocks: List[Dict[str, Any]],
    range_from: float = 0.0,
    range_to: Optional[float] = None
) -> str:
    blocks = filter_blocks_by_range(caption_blocks, range_from, range_to)
    lines = []
    for i, b in enumerate(blocks, start=1):
        lines.append(str(i))
        t_start = format_srt_timestamp(b["start"])
        t_end = format_srt_timestamp(b["end"])
        lines.append(f"{t_start} --> {t_end}")
        lines.append(b.get("text", "").strip())
        lines.append("")
    return "\n".join(lines)


def generate_vtt(
    caption_blocks: List[Dict[str, Any]],
    range_from: float = 0.0,
    range_to: Optional[float] = None
) -> str:
    blocks = filter_blocks_by_range(caption_blocks, range_from, range_to)
    lines = ["WEBVTT", ""]
    for i, b in enumerate(blocks, start=1):
        t_start = format_vtt_timestamp(b["start"])
        t_end = format_vtt_timestamp(b["end"])
        lines.append(f"{i}")
        lines.append(f"{t_start} --> {t_end}")
        lines.append(b.get("text", "").strip())
        lines.append("")
    return "\n".join(lines)


def generate_txt(
    caption_blocks: List[Dict[str, Any]],
    range_from: float = 0.0,
    range_to: Optional[float] = None
) -> str:
    blocks = filter_blocks_by_range(caption_blocks, range_from, range_to)
    return " ".join([b.get("text", "").strip() for b in blocks if b.get("text")])
