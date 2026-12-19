const consonants = Object.fromEntries(
  Array.from('कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह').map((c, i) => [
    c,
    'k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h'.split(' ')[i],
  ]),
)
const vowels = {
  अ: 'a',
  आ: 'aa',
  इ: 'i',
  ई: 'ee',
  उ: 'u',
  ऊ: 'oo',
  ऋ: 'ri',
  ए: 'e',
  ऐ: 'ai',
  ओ: 'o',
  औ: 'au',
  'ा': 'a',
  'ि': 'i',
  'ी': 'i',
  'ु': 'u',
  'ू': 'oo',
  'ृ': 'ri',
  'े': 'e',
  'ै': 'ai',
  'ो': 'o',
  'ौ': 'au',
  '्': '',
  'ं': 'n',
  'ँ': 'n',
  '़': '',

  'ॉ': 'o',
}
export function roman(text, common) {
  return text
    .normalize('NFC')
    .replace(/([\u0900-\u0963])[\u200c\u200d](?=[\u0900-\u0963])/gu, '$1')
    .replace(/[\u0900-\u0963]+/gu, (word) => {
      if (common[word]) return common[word]
      // Some decoders add a nukta to loanwords. Keep Hindi r/rrh distinct.
      const plain = word.replace(/([कखगजफ])़/gu, '$1')
      if (common[plain]) return common[plain]
      return Array.from(word)
        .map((c, i) =>
          consonants[c]
            ? consonants[c] + (consonants[word[i + 1]] || ['ं', 'ँ'].includes(word[i + 1]) ? 'a' : '')
            : (vowels[c] ?? c),
        )
        .join('')
    })
    .replace(/।/g, '.')
}

// Joining split postpositions keeps both word boundaries as the outer edges.
// Leave capitalization, punctuation, pauses and explicit corrections intact.
export function joinHinglish(words, rules = new Map()) {
  // Preserve the original boundaries of any saved spelling, even when
  // only part of the saved phrase would have been joined.
  const protectedWords = new Set()
  if (rules.size) {
    for (let i = 0; i < words.length; i++) {
      const match = spellingMatch(words, i, rules)
      if (match) for (const w of match.phrase) protectedWords.add(w)
    }
  }
  const output = []
  for (const [i, word] of words.entries()) {
    const left = output.at(-1)
    if (left && !protectedWords.has(words[i - 1]) && !protectedWords.has(word)) {
      const gapMs = Math.round((word.start - left.end) * 1000)
      if (gapMs <= 380 && left.text === 'Dr.' && /^[A-Z]/.test(word.text)) left.text = 'Doctor'
      if (
        gapMs <= 120 &&
        /^(us|is|un|in|kis|jis|aap|sab)$/i.test(left.text) &&
        left.text !== left.text.toUpperCase() &&
        /^(ka|ke|ki|ko)[.,!?]*$/.test(word.text)
      ) {
        left.text += word.text
        left.end = word.end
        continue
      }
    }
    output.push({ ...word })
  }
  return output
}

export const spellingKey = 'capbox-spellings-v1'
const parts = (s) => s.trim().split(/\s+/).filter(Boolean)
const core = (s) => s.replace(/^[“"'(]+|[.?!,;:…)"'”]+$/gu, '').toLowerCase()

export function readSpellings(value) {
  const rules = new Map()
  for (const line of value.split('\n')) {
    if (!line.trim()) continue
    const [from, to, ...extra] = line.split('=').map(parts)
    if (
      !from.length ||
      !to?.length ||
      extra.length ||
      from.some((w) => !core(w)) ||
      from.length > 6 ||
      to.length > 6
    )
      throw new Error(
        'Use one pair per line, like “yutub = YouTube”. Each side can have up to six words.',
      )
    rules.set(from.map(core).join(' '), to)
  }
  return rules
}

function joined(words, i, n) {
  for (let j = i + 1; j < i + n; j++) {
    if (words[j].start - words[j - 1].end > 0.3 || /[.!?]$/.test(words[j - 1].text)) return false
  }
  return true
}

function spellingMatch(words, i, rules) {
  for (let n = Math.min(6, words.length - i); n > 0; n--) {
    const phrase = words.slice(i, i + n)
    const replacement = rules.get(phrase.map((w) => core(w.text)).join(' '))
    if (replacement && joined(words, i, n)) return { phrase, replacement }
  }
}

// Whole-word, longest match first. Never reprocess a replacement. Preserve
// word times for a spelling change and retime only a merged or split phrase.
export function applySpellings(words, rules) {
  if (!rules.size) return words
  const result = []
  for (let i = 0; i < words.length; ) {
    const match = spellingMatch(words, i, rules)
    if (match) {
      const { phrase, replacement } = match
      const n = phrase.length
      const first = phrase[0],
        last = phrase.at(-1)
      const leading = first.text.match(/^[“"'(]+/)?.[0] || ''
      const trailing = last.text.match(/[.?!,;:…)"'”]+$/)?.[0] || ''
      const step = (last.end - first.start) / replacement.length
      replacement.forEach((term, k) => {
        const source =
          n === replacement.length
            ? phrase[k]
            : {
                ...first,
                start: first.start + k * step,
                end: k === replacement.length - 1 ? last.end : first.start + (k + 1) * step,
              }
        const text =
          (k === 0 ? leading : '') +
          term +
          (k === replacement.length - 1 && !/[.?!,]$/.test(term) ? trailing : '')
        result.push({ ...source, text })
      })
      i += n
    } else result.push(words[i++])
  }
  return result
}

// Only restore a title when two consecutive Hindi tokens sound like two
// consecutive title words. A filename alone must never generate any speech.
function sound(word) {
  return word
    .toLowerCase()
    .replace(/c(?=[iey])/g, 's')
    .replace(/[cq]/g, 'k')
    .replace(/w/g, 'v')
    .replace(/ph/g, 'f')
    .replace(/z/g, 's')
    .replace(/sh$/, 's')
    .replace(/[ei]+/g, 'i')
    .replace(/[aou]+/g, 'a')
    .replace(/(.)\1+/g, '$1')
}
export function restoreTitle(words, title) {
  const terms = title.match(/[a-z]+/gi)?.slice(0, 16) || []
  const pairs = new Map()
  for (let i = 1; i < terms.length; i++) {
    const a = terms[i - 1],
      b = terms[i]
    if (a.length < 3 || b.length < 3 || a.length + b.length < 9) continue
    pairs.set(sound(a) + ' ' + sound(b), [a, b])
  }
  for (let i = 1; i < words.length; i++) {
    const a = words[i - 1],
      b = words[i]
    if (!a.devanagari || !b.devanagari || !joined(words, i - 1, 2)) continue
    const pair = pairs.get(sound(core(a.text)) + ' ' + sound(core(b.text)))
    if (pair) {
      a.text = a.text.replace(/[a-z]+/i, () => pair[0])
      b.text = b.text.replace(/[a-z]+/i, () => pair[1])
    }
  }
}

// A saved phrase may straddle two visual lines. Work on the continuous
// word timeline and return untouched blocks as-is, including custom timing.
export function correctBlocks(blocks, rules) {
  if (!rules.size) return blocks
  const words = blocks.flatMap((b, index) => b.words.map((w) => ({ ...w, index })))
  const updated = blocks.map((b) => ({ ...b, words: [] }))
  for (const { index, ...word } of applySpellings(words, rules)) updated[index].words.push(word)
  return updated.flatMap((b, i) => {
    const original = blocks[i]
    if (!original.words.length) return [original]
    if (!b.words.length) return []
    const text = b.words.map((w) => w.text).join(' ')
    if (text === original.text) return [original]
    return [{ ...b, text, start: b.words[0].start, end: b.words.at(-1).end }]
  })
}

// Flag suspicious text for a human to hear. Never invent a replacement.
export function needsReview(text) {
  return /\uFFFD|[a-z][\u3040-\u30ff\u3400-\u9fff]|[\u3040-\u30ff\u3400-\u9fff][a-z]|[bcdfghjklmnpqrstvwxz]{7}|\b([a-z]+)(?:\s+\1){3}\b/i.test(
    text,
  )
}
