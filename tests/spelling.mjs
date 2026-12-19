import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { roman, restoreTitle, applySpellings, readSpellings } from '../static/js/spelling.js'
const common = JSON.parse(readFileSync(new URL('../static/js/hinglish.json', import.meta.url)))
const tokens = (text) =>
  text.split(' ').map((text, i) => ({ text, start: i / 4, end: (i + 1) / 4, devanagari: true }))
const phrase = (words) => words.map((w) => w.text).join(' ')
assert.equal(
  roman('भाई, आपने उसकी मूवी देखी? C++ में editing।', common),
  'bhai, aapne uski movie dekhi? C++ mein editing.',
)
const title = tokens('aaj sikret vars, phir')
restoreTitle(title, 'Secret Wars Time !')
assert.equal(phrase(title), 'aaj Secret Wars, phir')
const unrelated = tokens('aaj sikret baat')
restoreTitle(unrelated, 'Secret Wars Time !')
assert.equal(phrase(unrelated), 'aaj sikret baat')
const english = tokens('secrete words').map((w) => ({ ...w, devanagari: false }))
restoreTitle(english, 'Secret Words')
assert.equal(phrase(english), 'secrete words')
const rules = readSpellings(
  'sustom = Sue Storm\nnyu = new\nnyu york = New York\nnew = other\ni phone = iPhone',
)
const corrected = applySpellings(tokens('Sustom, NYU York! nyu nyuman i phone.'), rules)
assert.equal(phrase(corrected), 'Sue Storm, New York! new nyuman iPhone.')
assert.equal(corrected[1].end, 0.25)
assert.equal(corrected.at(-1).start, 1.25)
assert.equal(corrected.at(-1).end, 1.75)
assert.ok(corrected.every((w, i) => w.start < w.end && w.end <= (corrected[i + 1]?.start ?? Infinity)))
const pause = tokens('i phone')
pause[1].start = 1
pause[1].end = 1.2
assert.equal(phrase(applySpellings(pause, rules)), 'i phone')
assert.equal(phrase(applySpellings(tokens('i. phone'), rules)), 'i. phone')
assert.equal(phrase(applySpellings([], rules)), '')
assert.throws(() => readSpellings('x ='))
assert.throws(() => readSpellings('x = y = z'))
console.log('Spelling, title matching, punctuation, pauses and word timing passed')
import { correctBlocks, needsReview } from '../static/js/spelling.js'
const [first, second, third] = tokens('i phone works')
const correctedBlocks = correctBlocks(
  [
    { text: 'i', words: [first] },
    { text: 'phone works', words: [second, third] },
  ],
  rules,
)
assert.deepEqual(
  correctedBlocks.map((b) => [b.text, b.start, b.end]),
  [
    ['iPhone', 0, 0.5],
    ['works', 0.5, 0.75],
  ],
)

assert.ok(needsReview('akhar\u30c7en'))
assert.ok(needsReview('toh toh toh toh'))
assert.ok(!needsReview('toh bhai main'))

import { joinHinglish } from '../static/js/spelling.js'
const split = tokens('Dr. Rao jis ke ghar sab ko, US ka us. ki')
const merged = joinHinglish(split)
assert.equal(phrase(merged), 'Doctor Rao jiske ghar sabko, US ka us. ki')
assert.equal(merged[2].start, split[2].start)
assert.equal(merged[2].end, split[3].end)
assert.equal(split[2].text, 'jis')
const spaced = tokens('un ki')
spaced[1].start += 0.16
assert.equal(phrase(joinHinglish(spaced)), 'un ki')
const spelling = readSpellings('us ki baat = custom phrase')
assert.equal(
  phrase(applySpellings(joinHinglish(tokens('us ki baat'), spelling), spelling)),
  'custom phrase',
)
assert.equal(roman('काफ़ी पढ़ना साइंटिस्‍ट', common), 'kaafi padhna scientist')
const delayedName = tokens('Dr. Rao')
delayedName[1].start = 0.55
delayedName[1].end = 0.75
assert.equal(phrase(joinHinglish(delayedName)), 'Doctor Rao')
delayedName[1].start = 0.7
assert.equal(phrase(joinHinglish(delayedName)), 'Dr. Rao')
