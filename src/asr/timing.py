"""Refine Whisper starts near speech after pauses. Mirrors static/js/timing.js."""

import numpy as np


def speech_edges(samples):
    # 160 samples = 10 ms at Whisper's input rate.
    if len(samples) < 160:
        return []
    frames = samples[: len(samples) // 160 * 160].reshape(-1, 160)
    levels = np.sqrt(np.einsum("ij,ij->i", frames, frames) / 160)
    floor, peak = np.percentile(levels, [8, 95], method="lower")
    if peak == 0:
        peak = levels.max()
    if peak == 0:
        return []
    # With very few pauses the lower percentile can still be voiced.
    if floor > 0.3 * peak:
        floor = 0
    voiced = levels > max(0.045 * peak, 1.55 * floor)
    sustained = np.convolve(voiced, np.ones(6, dtype=int), mode="full")[5:] >= 4
    indices = np.flatnonzero(voiced & sustained)
    # Each speech onset belongs to only one word.
    return [
        (prev / 100, on / 100)
        for prev, on in zip(np.r_[0, indices[:-1] + 1], indices)
        if on - prev >= 9
    ]


def refine_starts(words, samples, duration):
    if not words or duration <= 0:
        return []
    edges = speech_edges(samples)
    edge = 0
    minimum = min(0.045, duration / len(words))
    starts = []
    for i, word in enumerate(words):
        t = word["start"]
        while edge < len(edges) and edges[edge][1] < t - 0.035:
            edge += 1
        if edge < len(edges):
            quiet, on = edges[edge]
            limit = words[i + 1]["start"] if i + 1 < len(words) else word["end"]
            if (
                t >= quiet - (0.1 if on - quiet > 0.25 else 0.035)
                and on + 0.06 < limit
                and (on - t <= 0.65 or i == 0 or quiet + 0.08 >= t)
            ):
                # A brief sound between pauses can be a breath or a click.
                # Require room for the later onset before the next word.
                if on - quiet >= 0.15 and edge + 1 < len(edges):
                    stop, resume = edges[edge + 1]
                    if (stop - on < 0.06 and resume - stop >= 0.15
                            and resume + 0.06 < limit and resume - t <= 0.65):
                        edge += 1
                        on = resume
                t = on - 0.02
                edge += 1
        starts.append(max(0, min(t, duration)))

    # Split coincident timestamps locally. Preserve the next good anchor.
    for i in range(1, len(starts)):
        if starts[i] - starts[i - 1] < minimum:
            mid = (starts[i] + starts[i - 1]) / 2
            starts[i - 1] = max(
                starts[i - 2] + minimum if i >= 2 else 0, mid - minimum / 2
            )
            starts[i] = max(starts[i - 1] + minimum, mid + minimum / 2)
    right = duration
    for i in reversed(range(len(words))):
        starts[i] = max(0, min(starts[i], right - minimum))
        right = starts[i]
    starts.append(duration)
    return [
        dict(
            w,
            start=round(float(starts[i]), 3),
            end=round(float(min(starts[i + 1], max(starts[i] + minimum, w["end"]))), 3),
        )
        for i, w in enumerate(words)
    ]


def speech_cuts(samples):
    """Find substantial pauses before fast speech fills a decoder window."""
    start = 0.0
    cuts = [0]
    duration = len(samples) / 16000
    if duration <= 24:
        return cuts
    edges = speech_edges(samples)
    while duration - start > 24:
        candidates = [
            (a, b) for a, b in edges
            if b - a >= 0.18 and a >= start + 13 and b <= duration - 6
        ]
        if not candidates:
            break
        # Prefer a gap near 20 seconds, with longer pauses breaking close ties.
        a, b = min(
            candidates,
            key=lambda edge: abs(sum(edge) / 2 - start - 20)
            - 3 * min(1, edge[1] - edge[0]),
        )
        start = int((a + b) * 50) / 100
        cuts.append(round(start * 16000))
    return cuts
