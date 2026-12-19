import { focusIndex } from './pairs.js'

const $ = (id) => document.getElementById(id)
const peaks = { trans_swoosh_01: 0.176, trans_whoosh_01: 0.224, fun_bubble_01: 0.148 }
// Fixed patterns make scrubbing, project reloads and renders sound alike.
const mixes = {
  flow: [
    'Natural mix',
    1.3,
    [
      'ui_tap_01',
      'trans_swoosh_01',
      'ui_click_01',
      'ui_pop_01',
      'ui_tap_01',
      'bell_chime_01',
      'ui_click_01',
      'trans_whoosh_01',
    ],
  ],
  punchy: [
    'Impact mix',
    1.7,
    [
      'impact_thud_01',
      'ui_click_01',
      'trans_whoosh_01',
      'impact_boom_01',
      'ui_tap_01',
      'trans_swoosh_01',
    ],
  ],
  playful: [
    'Playful mix',
    1.1,
    ['fun_bubble_01', 'ui_tap_01', 'ui_pop_01', 'bell_ding_01', 'ui_click_01', 'fun_bounce_01'],
  ],
}
export function cues(blocks, style, track) {
  if (track.enabled === false) return []
  const mix = mixes[track.id],
    events = []
  let last = -Infinity
  for (const b of blocks) {
    const words = b.words.filter((w) => w.type !== 'spacing')
    if (!words.length) continue
    const selected =
      track.trigger === 'word'
        ? words
        : track.trigger === 'start'
          ? [words[0]]
          : track.trigger === 'marked'
            ? words.filter((w) => w.is_highlight)
            : [words[focusIndex(words, style)]]
    for (const word of selected) {
      if (mix && track.trigger !== 'marked' && word.start - last < mix[1]) continue
      const i = events.length
      const id = mix ? mix[2][i % mix[2].length] : track.id
      const gain = mix ? [0.86, 0.64, 0.78, 1, 0.68, 0.8, 0.7][i % 7] : 1
      events.push({ id, time: Math.max(0, word.start - (peaks[id] || 0)), gain })
      last = word.start
    }
  }
  return events.sort((a, b) => a.time - b.time)
}

export async function loadEffects(context, events) {
  const buffers = new Map()
  for (const id of new Set(events.map((e) => e.id))) {
    const res = await fetch('/sfx/files/' + encodeURIComponent(id) + '.wav')
    if (!res.ok) throw new Error('Could not load this sound.')
    buffers.set(id, await context.decodeAudioData(await res.arrayBuffer()))
  }
  return buffers
}

export function soundPanel(video, getProject, changed, warn) {
  let audio,
    library,
    track,
    cursor = 0,
    buffers = new Map(),
    generation = 0
  const playing = new Set()
  const enabled = $('effects'),
    sound = $('sound'),
    trigger = $('trigger'),
    volume = $('volume')
  function stop() {
    generation++
    for (const node of playing) node.stop()
    playing.clear()
    cursor = 0
  }
  function play(event, delay = 0, offset = 0) {
    const buffer = buffers.get(event.id)
    if (!buffer || offset >= buffer.duration) return
    const node = audio.createBufferSource(),
      gain = audio.createGain()
    gain.gain.value = (Number(volume.value) / 100) * event.gain
    node.buffer = buffer
    node.connect(gain).connect(audio.destination)
    playing.add(node)
    node.onended = () => playing.delete(node)
    node.start(audio.currentTime + delay, offset)
  }
  async function load() {
    const id = sound.value
    if (!id || !enabled.checked) return
    audio ??= new AudioContext()
    await audio.resume()
    const events = (mixes[id]?.[2] || [id]).map((id) => ({ id })).filter((e) => !buffers.has(e.id))
    for (const [k, v] of await loadEffects(audio, events)) buffers.set(k, v)
  }
  function sync() {
    stop()
    const p = getProject()
    if (!p) return
    track = {
      enabled: enabled.checked,
      id: sound.value,
      trigger: trigger.value,
      volume: Number(volume.value),
      events: [],
    }
    if (track.id) track.events = cues(p.caption_blocks, p.style, track)
    p.sfx_track = track
    $('level').textContent = volume.value + '%'
    sound.disabled = trigger.disabled = volume.disabled = $('audition').disabled = !track.enabled
    const mix = mixes[track.id]
    $('cueCount').textContent = !track.enabled
      ? 'Original audio only'
      : track.events.length +
        ' cues · ' +
        (trigger.value === 'marked'
          ? 'Choose Emphasis from a caption’s gear.'
          : mix
            ? 'Rotates sounds with at least ' + mix[1] + 's between accents.'
            : 'Choose a mix for more variety.')
    $('audition').textContent = mix ? 'Preview mix' : 'Preview sound'
    trigger.querySelector('[value=word]').textContent = mix ? 'Spaced words' : 'Every word'
  }
  async function setup() {
    stop()
    const p = getProject()
    if (!library) {
      library = await fetch('/sfx/lib.json').then((r) => r.json())
      for (const [id, [name]] of Object.entries(mixes)) sound.add(new Option(name, id))
      for (const item of library) sound.add(new Option(item.name, item.id))
    }
    if (p !== getProject()) return
    const prev = p.sfx_track || {}
    enabled.checked = Boolean(prev.id) && prev.enabled !== false
    sound.value = prev.id || 'flow'
    if (!sound.value) sound.value = 'flow'
    trigger.value = prev.trigger || 'focus'
    volume.value = prev.volume ?? 18
    sync()
  }
  function tick() {
    if (!track?.enabled || video.muted || video.paused || video.seeking || video.readyState < 3) return
    const t = video.currentTime
    while (cursor < track.events.length && track.events[cursor].time < t + 0.085) {
      const event = track.events[cursor],
        delta = event.time - t
      if (delta >= -0.075 && !buffers.has(event.id)) break
      cursor++
      if (delta >= -0.075) play(event, Math.max(0, delta), Math.max(0, -delta))
    }
  }
  for (const event of ['pause', 'seeking', 'volumechange', 'waiting', 'emptied'])
    video.addEventListener(event, stop)
  video.addEventListener('play', () => {
    stop()
    load().catch(warn)
  })
  $('audition').onclick = async () => {
    video.pause()
    stop()
    const token = generation
    try {
      await load()
      if (token === generation)
        (mixes[sound.value]?.[2] || [sound.value])
          .slice(0, 3)
          .forEach((id, i) => play({ id, gain: 1 }, i * 0.65))
    } catch (e) {
      warn(e)
    }
  }
  enabled.onchange = () => {
    changed()
    if (enabled.checked && !video.paused) load().catch(warn)
  }
  sound.onchange = () => {
    changed()
    if (sound.value) $('audition').click()
  }
  trigger.onchange = volume.oninput = changed
  return { setup, sync, tick }
}
