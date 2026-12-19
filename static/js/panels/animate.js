import { effects, setMotion } from '../motion.js'
import { paint } from '../canvas.js'
import { loadPair } from '../pairs.js'
import { presets } from './templates.js'

const $ = (id) => document.getElementById(id)
const names = { inherit: 'Follow all', preset: 'Default', off: 'None', ...effects }
const groups = [
  ['Basics', ['inherit', 'preset', 'off', 'pop', 'bounce', 'spring', 'slam', 'zoom_in', 'zoom_out']],
  ['Movement', ['rise', 'drop', 'left', 'right', 'tilt', 'flip', 'shake', 'stretch', 'glitch']],
  ['Reveals', ['fade', 'blur', 'typewriter', 'wipe', 'echo', 'glow']],
  ['Emphasis', ['highlight', 'karaoke', 'underline']],
]
export function animationPanel(getProject, changed, warn) {
  const target = $('motionTarget')
  const panel = $('animate')
  const grid = $('motionChoices')
  const canvas = $('motionSample')
  const reduce = matchMedia('(prefers-reduced-motion: reduce)')
  let face = '',
    frame,
    version = 0
  function stop() {
    version++
    cancelAnimationFrame(frame)
  }
  async function preview(effect, explicit = false) {
    stop()
    const token = version
    const style = { ...getProject().style }
    if (effect) setMotion(style, face, effect)
    const sample = presets.find((p) => p.id === style.template_id)?.sample || 'Make it yours'
    const words = sample.split(' ').map((text, i) => ({ text, start: i * 0.39, end: (i + 1) * 0.39 }))
    // Show both faces even when the current line is too short to have an accent.
    if (style.keyword_scale) words.at(-1).is_highlight = true
    const block = { start: 0, end: words.at(-1).end, words }
    style.position_y = style.animation === 'studio_glow' ? 45 : style.keyword_scale ? 50 : 57
    style.font_size = style.keyword_scale ? 365 : 474
    if (style.template_id === 'citadel') style.font_size = 500
    if (style.keyword_scale) await loadPair(style)
    else await document.fonts.ready
    if (token !== version || panel.hidden) return
    const start = performance.now()
    const tick = (now) => {
      const time = reduce.matches && !explicit ? block.end : Math.min(block.end, (now - start) / 1000)
      paint(canvas, block, style, time)
      if (time < block.end) frame = requestAnimationFrame(tick)
    }
    tick(start)
  }
  function refresh() {
    const s = getProject().style
    const selected = face ? s.font_motions?.[face] || 'inherit' : s.word_motion || 'preset'
    const global = names[s.word_motion] || 'Default'
    $('motionReset').disabled = !s.word_motion && !s.font_motions
    // A single-font preset can reuse a face customized in an earlier pairing.
    target.querySelector('[data-field="keyword_font"]').hidden = !s.keyword_scale
    for (const button of target.children) {
      const font = s[button.dataset.field] || ''
      button.setAttribute('aria-pressed', !button.hidden && font === face)
      button.querySelector('small').textContent = names[s.font_motions?.[font]] || global
      button.title = font || 'All captions'
    }
    $('motionScope').textContent = face ? face + ' · Entire video' : 'All fonts · Entire video'
    for (const button of grid.querySelectorAll('button')) {
      button.hidden = button.dataset.effect === 'inherit' && !face
      button.setAttribute('aria-pressed', button.dataset.effect === selected)
    }
    $('motionHint').textContent = face
      ? 'Follow all uses the All words setting.'
      : s.font_motions
        ? 'Choosing an effect here replaces individual font settings.'
        : 'Default uses the original style. None keeps the word timing.'
    preview().catch(warn)
  }
  for (const button of target.children)
    button.onclick = () => {
      face = getProject().style[button.dataset.field] || ''
      refresh()
    }
  for (const [title, ids] of groups) {
    const heading = document.createElement('h3')
    heading.textContent = title
    grid.append(heading)
    for (const id of ids) {
      const button = document.createElement('button')
      button.dataset.effect = id
      button.textContent = names[id]
      button.onpointerenter = (event) => {
        if (event.pointerType === 'mouse' && !reduce.matches) preview(id).catch(warn)
      }
      button.onfocus = () => {
        if (button.matches(':focus-visible') && !reduce.matches) preview(id).catch(warn)
      }
      button.onclick = () => {
        setMotion(getProject().style, face, id)
        refresh()
        changed()
      }
      grid.append(button)
    }
  }
  grid.onpointerleave = grid.onfocusout = () => {
    if (!panel.hidden && getProject()) preview().catch(warn)
  }
  $('motionReset').onclick = () => {
    setMotion(getProject().style, '', 'preset')
    face = ''
    refresh()
    changed()
  }
  $('replayMotion').onclick = () => preview(null, true).catch(warn)
  return {
    stop,
    open() {
      face = ''
      grid.scrollTop = 0
      refresh()
    },
  }
}
