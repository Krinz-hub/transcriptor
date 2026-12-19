"""Mix a sparse, editor-timed cue list into a bounded-memory mono stem."""

import json
import math
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "static" / "sfx"
CATALOG = {
    s["id"]: ROOT / s["file"] for s in json.loads((ROOT / "lib.json").read_text())
}
RATE = 44100


def make_stem(path, track, start, duration):
    if (
        not isinstance(track, dict)
        or track.get("enabled") is False
        or not track.get("id")
        or not track.get("volume")
    ):
        return False
    gain = min(1, max(0, float(track["volume"]) / 100))
    size = math.ceil(duration * RATE)
    cues = track.get("events")
    if cues is None:
        cues = [
            {"time": t, "id": track["id"], "gain": 1} for t in track.get("times", [])
        ]
    events = []
    cache = {}
    for cue in cues:
        key = cue["id"]
        if key not in cache:
            with wave.open(str(CATALOG[key]), "rb") as src:
                cache[key] = np.frombuffer(
                    src.readframes(src.getnframes()), dtype="<i2"
                )
        offset = round((cue["time"] - start) * RATE)
        if offset < size and offset + len(cache[key]) > 0:
            events.append((offset, cache[key], cue["gain"]))
    events.sort(key=lambda e: e[0])
    if not events:
        return False
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        cursor = 0
        for pos in range(0, size, RATE):
            buf = np.zeros(min(RATE, size - pos), dtype=np.float32)
            while (
                cursor < len(events)
                and events[cursor][0] + len(events[cursor][1]) <= pos
            ):
                cursor += 1
            for i in range(cursor, len(events)):
                onset, samples, level = events[i]
                offset = onset - pos
                if offset >= len(buf):
                    break
                lo, hi = max(0, offset), min(len(buf), offset + len(samples))
                buf[lo:hi] += level * samples[lo - offset : hi - offset]
            out.writeframes((buf * gain).clip(-32768, 32767).astype("<i2").tobytes())
    return True


def mix_filter(index):
    return (
        f"[0:a:0][{index}:a]amix=inputs=2:duration=first:normalize=0,"
        "alimiter=limit=0.97:level=false:latency=true[mixed]"
    )
