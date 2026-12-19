// Use the media timeline for both real-time preview and frame-by-frame export.
export function blockIndex(blocks, time) {
  let low = 0,
    high = blocks.length
  while (low < high) {
    const mid = (low + high) >> 1
    if (blocks[mid].start <= time) low = mid + 1
    else high = mid
  }
  const b = blocks[low - 1]
  return b && (time < b.end || blocks[low]?.start - b.end < 0.35) ? low - 1 : -1
}

// 10 ms RMS bins keep the waveform cheap enough for the browser worker.
export function energy(samples) {
  const levels = new Float32Array(Math.ceil(samples.length / 160))
  for (let i = 0; i < levels.length; i++) {
    let sum = 0
    const end = Math.min(samples.length, (i + 1) * 160)
    for (let j = i * 160; j < end; j++) sum += samples[j] * samples[j]
    levels[i] = Math.sqrt(sum / (end - i * 160))
  }
  return levels
}

// Require several voiced bins on the far side of a pause to reject isolated clicks.
function speechEdges(levels) {
  const sorted = Float32Array.from(levels).sort()
  const floor = sorted[Math.floor(levels.length * 0.08)],
    peak = sorted[Math.floor(levels.length * 0.95)] || sorted.at(-1)
  if (!peak) return []
  const gate = Math.max(0.045 * peak, floor > peak * 0.3 ? 0 : 1.55 * floor)
  const edges = []
  let quiet = 0
  for (let i = 0; i < levels.length; i++) {
    if (levels[i] <= gate) continue
    let voiced = 0
    for (let j = i; j < i + 6; j++) if (levels[j] > gate) voiced++
    if (voiced < 4) continue
    if (i - quiet >= 9) edges.push({ from: quiet / 100, on: i / 100 })
    quiet = i + 1
  }
  return edges
}

// Preserve attention timestamps in continuous speech. Correct a timestamp inside
// a quiet gap only when there is room before the next independently timed word.
export function alignWords(words, levels, duration) {
  if (!words.length || !(duration > 0)) return []
  const edges = speechEdges(levels)
  const min = Math.min(0.045, duration / words.length)
  const starts = []
  let edge = 0
  for (let i = 0; i < words.length; i++) {
    const w = words[i],
      next = words[i + 1]
    let t = w.start ?? words[i - 1]?.end ?? 0
    while (edge < edges.length && edges[edge].on < t - 0.035) edge++
    const gap = edges[edge]
    const limit = next?.start ?? w.end ?? duration
    if (
      gap &&
      t >= gap.from - (gap.on - gap.from > 0.25 ? 0.1 : 0.035) &&
      gap.on + 0.06 < limit &&
      (gap.on - t <= 0.65 || i === 0 || gap.from + 0.08 >= t)
    ) {
      // Ignore a brief sound between pauses only when the next word
      // leaves room for the later onset. Keep the original section cuts.
      const following = edges[edge + 1]
      if (
        following &&
        gap.on - gap.from >= 0.15 &&
        following.from - gap.on < 0.06 &&
        following.on - following.from >= 0.15 &&
        following.on + 0.06 < limit &&
        following.on - t <= 0.65
      )
        edge++
      t = edges[edge].on - 0.02
      edge++
    }
    starts.push(Math.max(0, Math.min(t, duration)))
  }
  // Repeated token times are common in fast speech. Share the correction
  // between neighbors instead of pushing every later word forward.
  for (let i = 1; i < starts.length; i++) {
    if (starts[i] - starts[i - 1] < min) {
      const mid = (starts[i] + starts[i - 1]) / 2
      starts[i - 1] = Math.max((starts[i - 2] ?? -min) + min, mid - min / 2)
      starts[i] = Math.max(starts[i - 1] + min, mid + min / 2)
    }
  }
  let right = duration
  for (let i = starts.length - 1; i >= 0; i--) {
    starts[i] = Math.max(0, Math.min(starts[i], right - min))
    right = starts[i]
  }
  return words.map((w, i) => {
    const start = starts[i],
      next = starts[i + 1] ?? duration
    const end = Math.min(next, Math.max(start + min, w.end ?? next))
    return { ...w, start, end }
  })
}

// Keep unchanged prefix/suffix anchors when a correction inserts or removes words.
// For a pure insertion, borrow time from one neighbor instead of the entire line.
export function editWords(block, text) {
  const tokens = text.trim().split(/\s+/).filter(Boolean)
  const old = block.words
  if (tokens.length === old.length) return tokens.map((text, i) => ({ ...old[i], text }))
  let left = 0,
    right = 0
  const limit = Math.min(tokens.length, old.length)
  while (left < limit && tokens[left] === old[left].text) left++
  while (right < limit - left && tokens.at(-1 - right) === old.at(-1 - right).text) right++
  if (left + right === old.length && old.length) {
    if (left) left--
    else right--
  }
  const n = tokens.length - left - right
  const start = old[left]?.start ?? block.start
  const end = old[old.length - right - 1]?.end ?? block.end
  const step = (end - start) / Math.max(1, n)
  const result = tokens.map((text, i) => {
    if (i < left) return { ...old[i] }
    if (i >= tokens.length - right) return { ...old[old.length - tokens.length + i] }
    const t = start + step * (i - left)
    const match =
      i === left ? old[left] : i === tokens.length - right - 1 ? old[old.length - right - 1] : null
    return {
      type: 'word',
      text,
      start: t,
      end: t + step,
      ...(match?.text === text && match.is_highlight ? { is_highlight: true } : {}),
    }
  })
  return result
}

export function retimeWords(words, starts, end) {
  if (starts.some((t, i) => !Number.isFinite(t) || t < 0 || t >= (starts[i + 1] ?? end))) return null
  return words.map((w, i) => {
    const next = starts[i + 1] ?? end
    // Preserve intentional gaps, while keeping continuous speech joined.
    const oldGap = words[i + 1]?.start - w.end
    const stop = oldGap > 0.01 && w.end > starts[i] ? Math.min(w.end, next) : next
    return { ...w, start: starts[i], end: stop }
  })
}

// Long, fast code-switching can fill Whisper's token budget before 30 s.
// Prefer a substantial pause near 20 s. Without one, retain the normal
// overlapping window so we never slice in the middle of a word.
export function speechCuts(levels) {
  const cuts = [0]
  const edges = speechEdges(levels)
  let start = 0
  while (levels.length / 100 - start > 24) {
    const candidates = edges.filter(
      ({ from, on }) => on - from >= 0.18 && from >= start + 13 && on <= levels.length / 100 - 6,
    )
    if (!candidates.length) break
    const rank = ({ from, on }) => Math.abs((from + on) / 2 - start - 20) - Math.min(1, on - from) * 3
    const { from, on } = candidates.reduce((a, b) => (rank(a) <= rank(b) ? a : b))
    start = Math.floor((from + on) * 50) / 100
    cuts.push(Math.round(start * 16000))
  }
  return cuts
}

// Retry a suspect decode once with stricter repetition control. A repeated
// word alone is common in natural speech and should not trigger a retry.
export function unstableChunks(chunks, duration) {
  for (let i = 0; i < chunks.length; i++) {
    const start = chunks[i].timestamp[0]
    if (start > duration + 0.1 || (i >= 4 && start === chunks[i - 4].timestamp[0])) return true
    if (
      i >= 7 &&
      chunks.slice(i - 5, i + 1).every((c, j) => c.text.trim() === chunks[i - 7 + j].text.trim())
    )
      return true
  }
  return false
}

// Filter impossible output before alignment can squeeze it back into the clip.
export function timedChunks(chunks, duration) {
  return chunks.filter(
    ({ timestamp: [start, end] }) =>
      Number.isFinite(start) &&
      start >= 0 &&
      start < duration &&
      (end == null || (Number.isFinite(end) && end >= start)),
  )
}
