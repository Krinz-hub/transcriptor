import assert from 'node:assert/strict'
import { alignWords, energy, blockIndex, retimeWords, editWords } from '../static/js/timing.js'
import { cues } from '../static/js/sounds.js'
const samples = new Float32Array(32000)
samples.fill(0.6, 8000, 12800)
samples.fill(0.35, 19200, 29200)
samples[3500] = 1
const words = [
  { text: 'Aaj', start: 0, end: 0.85 },
  { text: 'baat', start: 0.85, end: 1.4 },
  { text: 'ki', start: 1.4, end: 1.55 },
  { text: 'hai', start: 1.4, end: 3 },
]
const aligned = alignWords(words, energy(samples), 2)
assert.ok(Math.abs(aligned[0].start - 0.5) < 0.025)
assert.ok(Math.abs(aligned[1].start - 1.2) < 0.025)
assert.ok(aligned.every((w, i) => w.end > w.start && w.end <= (aligned[i + 1]?.start ?? 2)))
assert.equal(aligned.at(-1).end, 2)
const continuous = alignWords(words.slice(0, 2), energy(samples.fill(0.5)), 2)
assert.deepEqual(continuous, words.slice(0, 2))
const b = { start: 0.5, end: 2, words: aligned }
assert.equal(blockIndex([b], 0.499), -1)
assert.equal(blockIndex([b], 0.5), 0)
assert.equal(blockIndex([b], 2), -1)
assert.equal(blockIndex([b, { start: 2.1, end: 3 }], 2.02), 0)
const edit = editWords(b, 'Aaj bhi baat ki hai')
assert.equal(edit[2].start, aligned[1].start)
assert.equal(edit.at(-1).start, aligned.at(-1).start)
const corrected = retimeWords(aligned, [0.5, 1.2, 1.31, 1.5], 2)
assert.equal(corrected[2].start, 1.31)
assert.equal(corrected[1].end, 1.31)
assert.equal(retimeWords(aligned, [0.5, 1.2, 1.1, 1.5], 2), null)
const track = { id: 'ui_tap_01', trigger: 'word' }
assert.deepEqual(
  cues([{ words: corrected }], {}, track).map((e) => e.time),
  [0.5, 1.2, 1.31, 1.5],
)
assert.deepEqual(cues([{ words: corrected }], {}, { ...track, enabled: false }), [])
console.log('Alignment, duplicate times, manual timing, edit preservation and sound toggle passed')
import { speechCuts, timedChunks } from '../static/js/timing.js'
const longSpeech = new Float32Array(3600).fill(0.25)
assert.deepEqual(speechCuts(longSpeech), [0])
longSpeech.fill(0, 1900, 2100)
assert.equal(speechCuts(longSpeech).length, 2)
assert.ok(Math.abs(speechCuts(longSpeech)[1] / 16000 - 20) < 0.04)
assert.deepEqual(speechCuts(longSpeech.slice(0, 2200)), [0])
const chunks = [
  [0, 0.22],
  [0.22, 0.22],
  [0.3, null],
  [0.4, 0.1],
  [null, 1],
  [44, 44.2],
].map((timestamp) => ({ timestamp }))
assert.deepEqual(timedChunks(chunks, 1), chunks.slice(0, 3))

import { unstableChunks } from '../static/js/timing.js'
const chunksFor = (line) => line.split(' ').map((text, i) => ({ text, timestamp: [i / 5, (i + 1) / 5] }))
assert.equal(unstableChunks(chunksFor('bhai bhai ab chalo'), 2), false)
assert.equal(unstableChunks(chunksFor('ab haan ji haan ji haan ji haan ji'), 2), true)
assert.equal(unstableChunks(chunksFor('ek do teen chaar paanch'), 0.5), true)
assert.equal(
  unstableChunks(
    chunksFor('ek do teen chaar paanch').map((c) => ({ ...c, timestamp: [1, 1] })),
    2,
  ),
  true,
)

const interrupted = new Float32Array(100)
interrupted.fill(0.1, 25, 32)
interrupted.fill(0.6, 55, 100)
const afterBreath = [
  { start: 0.1, end: 0.7 },
  { start: 0.7, end: 1 },
]
assert.ok(Math.abs(alignWords(afterBreath, interrupted, 1)[0].start - 0.55) < 0.025)
const separateWords = [
  { start: 0.1, end: 0.32 },
  { start: 0.5, end: 1 },
]
assert.ok(Math.abs(alignWords(separateWords, interrupted, 1)[0].start - 0.25) < 0.025)
