import {
  roman,
  joinHinglish,
  restoreTitle,
  readSpellings,
  spellingKey,
  applySpellings,
} from './spelling.js'
import { alignWords, energy } from './timing.js'
import { presets, styleFor } from './panels/templates.js'
import { cues } from './sounds.js'

const jobs = new Map()
let database, activeURL
function open() {
  if (!database)
    database = new Promise((resolve, reject) => {
      const req = indexedDB.open('capbox', 1)
      req.onupgradeneeded = () => {
        for (const name of ['projects', 'media']) req.result.createObjectStore(name)
      }
      req.onerror = () => reject(req.error)
      req.onsuccess = () => resolve(req.result)
    })
  return database
}
async function db(stores, mode, fn) {
  const base = await open()
  return new Promise((resolve, reject) => {
    const tx = base.transaction(stores, mode)
    const req = fn((name) => tx.objectStore(name))
    tx.oncomplete = () => resolve(req?.result)
    tx.onabort = () =>
      reject(tx.error || new Error('Unable to save this project. Check your available storage.'))
  })
}
const get = (id, store = 'projects') => db(store, 'readonly', (s) => s(store).get(id))
async function save(p, file) {
  const { media_url, ...item } = p
  return db(['projects', 'media'], 'readwrite', (s) => {
    if (file) s('media').put(file, p.id)
    s('projects').put({ ...item, updated_at: Date.now() }, p.id)
  })
}
function attach(p, file) {
  if (activeURL) URL.revokeObjectURL(activeURL)
  activeURL = file ? URL.createObjectURL(file) : null
  return { ...p, media_url: activeURL || '/media/sample.mp4' }
}
async function metadata(file) {
  const v = document.createElement('video')
  v.preload = 'metadata'
  const url = URL.createObjectURL(file)
  try {
    await new Promise((resolve, reject) => {
      v.onloadedmetadata = resolve
      v.onerror = () =>
        reject(new Error('This browser cannot play the file. Try an H.264 MP4, MP3 or WAV.'))
      v.src = url
    })
    if (!(v.duration > 0 && v.duration <= 180))
      throw new Error('Choose a recording of up to 3 minutes with a known duration.')
    const ratio = v.videoWidth / v.videoHeight
    const aspect_ratio = v.videoWidth
      ? ['9:16', '4:5', '1:1', '16:9']
          .map((text) => {
            const [w, h] = text.split(':')
            return { text, distance: Math.abs(w / h - ratio) }
          })
          .sort((a, b) => a.distance - b.distance)[0].text
      : '9:16'
    return { duration: v.duration, audio_only: !v.videoWidth, aspect_ratio }
  } finally {
    URL.revokeObjectURL(url)
  }
}

function recognize(samples, language, model, progress, signal) {
  signal?.throwIfAborted()
  let cancel
  const worker = new Worker('/js/recognize.js', { type: 'module' })
  return new Promise((resolve, reject) => {
    cancel = () => reject(signal.reason)
    signal?.addEventListener('abort', cancel, { once: true })
    worker.onmessage = ({ data }) => {
      if (data.error) reject(new Error(data.error))
      else if (data.chunks || data.retry) resolve(data)
      else progress(data)
    }
    worker.onerror = (e) =>
      reject(
        new Error(
          e.message || 'This browser could not start Whisper. Try a recent desktop Chrome or Edge.',
        ),
      )
    worker.postMessage({ samples, language, model }, [samples.buffer])
  }).finally(() => {
    signal?.removeEventListener('abort', cancel)
    worker.terminate()
  })
}
async function transcribe(p, file, progress, signal) {
  const { language, words_per_line, model_name } = p.settings
  progress({ detail: 'Decoding audio locally…', percent: 2 })
  const context = new OfflineAudioContext(1, 1, 16000)
  const audio = await context.decodeAudioData(await file.arrayBuffer()).catch(() => {
    throw new Error('Unable to decode speech. Try an MP4 with AAC audio, MP3 or WAV.')
  })
  const samples = new Float32Array(audio.length)
  for (let i = 0; i < audio.numberOfChannels; i++) {
    const channel = audio.getChannelData(i)
    for (let j = 0; j < samples.length; j++) samples[j] += channel[j] / audio.numberOfChannels
  }
  signal?.throwIfAborted()
  // The recognizer transfers the sample buffer to a worker. Keep just the envelope.
  const levels = energy(samples)
  const model = language === 'hinglish' || model_name === 'small' ? 'small' : 'tiny'
  let result = samples.some((x) => Math.abs(x) > 0.0005)
    ? await recognize(samples, language, model, progress, signal)
    : { chunks: [], detected: null }
  if (result.retry) {
    progress({ detail: 'Hindi detected. Loading the Hinglish model…', percent: 8 })
    result = await recognize(result.retry, 'hinglish', 'small', progress, signal)
  }
  const { chunks, detected } = result
  p.settings.detected = detected
  const blocks = []
  const common = detected === 'hi' ? await fetch('/js/hinglish.json').then((r) => r.json()) : {}
  const tokens = chunks
    .map((c) => ({
      text: roman(c.text.trim(), common).trim(),
      devanagari: /[\u0900-\u097f]/u.test(c.text),
      start: c.timestamp[0],
      end: c.timestamp[1],
    }))
    .filter((w) => w.text)
  const rules = readSpellings(localStorage.getItem(spellingKey) || '')
  let words = alignWords(tokens, levels, p.duration)
  if (detected === 'hi') {
    restoreTitle(words, file.name.replace(/\.[^.]+$/, ''))
    words = joinHinglish(words, rules)
  }
  for (const { text, start, end } of applySpellings(words, rules)) {
    const prev = blocks.at(-1)
    if (
      !prev ||
      prev.words.length >= words_per_line ||
      start - prev.end > 0.38 ||
      /[.?!]$/.test(prev.text)
    )
      blocks.push({ id: crypto.randomUUID(), start, words: [] })
    const b = blocks.at(-1)
    b.words.push({ type: 'word', text, start, end })
    b.text = b.words.map((w) => w.text).join(' ')
    b.end = end
  }
  p.caption_blocks = blocks
  if (p.sfx_track?.id) p.sfx_track.events = cues(blocks, p.style, p.sfx_track)
}

export async function deviceRequest(url, options) {
  const { pathname, searchParams } = new URL(url, location.href)
  const [, , route, id, action] = pathname.split('/')
  if (route === 'jobs') return jobs.get(id) || {}
  const form = options.body instanceof FormData ? options.body : null
  const data = form
    ? Object.fromEntries(form)
    : options.body
      ? JSON.parse(options.body)
      : Object.fromEntries(searchParams)
  const progress = (info) => jobs.set(data.job_id, info)
  try {
    if (route === 'export') {
      const { render } = await import('./device-export.js')
      const project = await get(data.project_id)
      return new Response(
        await render(project, (await get(project.id, 'media')) || (await sample()), data, progress),
      )
    }
    if (route !== 'projects') throw new Error('Unavailable on device.')
    if (!id)
      return (await db('projects', 'readonly', (s) => s('projects').getAll())).sort(
        (a, b) => b.updated_at - a.updated_at,
      )
    if (id === 'sample' || id === 'upload') {
      const file = data.file
      const p = {
        id: 'p_' + crypto.randomUUID(),
        name: file ? file.name.replace(/\.[^.]+$/, '') : 'Sample clip',
        ...(await metadata(file || (await sample()))),
        style: styleFor(presets[0]),
        settings: {
          model_name: data.model_name || 'smart',
          language: data.language || 'hinglish',
          words_per_line: 3,
          detected: 'hi',
        },
      }
      if (file) await transcribe(p, file, progress, options.signal)
      else p.caption_blocks = (await fetch('/media/sample.json').then((r) => r.json())).caption_blocks
      await save(p, file)
      return attach(p, file)
    }
    if (options.method === 'DELETE')
      return db(['projects', 'media'], 'readwrite', (s) => {
        s('media').delete(id)
        s('projects').delete(id)
      })
    const p = await get(id)
    if (!p) throw new Error('This project is unavailable in this browser.')
    if (options.method === 'PUT') return save({ ...p, ...data })
    const file = await get(id, 'media')
    if (action === 'retranscribe') {
      p.settings.language = data.language
      p.settings.model_name = data.model_name || 'smart'
      await transcribe(p, file || (await sample()), progress, options.signal)
      await save(p)
      return { ...p, media_url: activeURL || '/media/sample.mp4' }
    }
    return attach(p, file)
  } finally {
    jobs.delete(data.job_id)
  }
}
const sample = () => fetch('/media/sample.mp4').then((r) => r.blob())
