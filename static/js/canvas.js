import { drawMotion, wordMotion } from './motion.js'
import { paintPair } from './pairs.js'
// Mirror renderer.py's normalized word timing and baseline placement.
function motion(type, elapsed, duration, unit) {
  const t = Math.min(1, Math.max(0, elapsed / Math.min(0.16, Math.max(0.055, duration * 0.65))))
  const ease = 1 - (1 - t) ** 2
  const pulse = Math.sin(t * Math.PI)
  switch (type) {
    case 'pop':
    case 'bounce':
      return [type === 'bounce' && t === 1 ? 1.04 : 1 + 0.16 * pulse, 0, 1]
    case 'marker':
    case 'none':
    case 'karaoke':
      return [0.84 + 0.16 * ease, 14 * (1 - ease) * unit, 0.45 + 0.55 * ease]
    case 'hormozi':
      return [1 + 0.14 * ease, -6 * ease * unit, 1]
    case 'glow_pulse':
      return [1 + 0.05 * pulse, 0, 1]
    case 'slide_up':
      return [1, (10 - 14 * ease) * unit, 1]
    case 'solo':
    case 'zoom_in':
      return [0.9 + 0.14 * (1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2), 0, 1]
    case 'fade':
      return [1, 0, 0.35 + 0.65 * t]
    case 'word_slide_in': {
      const slide =
        1 - (1 - Math.min(1, elapsed / Math.min(0.28, Math.max(0.055, duration * 0.85)))) ** 3
      return [0.94 + 0.06 * slide, 20 * (1 - slide) * unit, Math.min(1, slide * 1.15)]
    }
    default:
      return [1, 0, 1]
  }
}

export function paint(canvas, block, style, time) {
  const ctx = canvas.getContext('2d')
  const { width, height } = canvas
  ctx.clearRect(0, 0, width, height)
  if (!block) return
  if (style.keyword_scale) return paintPair(ctx, block, style, time)
  const type = style.animation
  const custom = wordMotion(style, style.font_family)
  const unit = height / 1080
  const family = style.italic ? 'Editorial' : style.font_family === 'Anton' ? 'Anton' : 'Inter'
  const font = (size) => (family === 'Inter' ? '700 ' : '') + Math.round(size) + 'px ' + family
  const words = block.words.filter((w) => w.type !== 'spacing')
  const active = Math.max(
    0,
    words.findLastIndex((w) => w.start <= time),
  )
  const texts = words.map((w) => (style.text_case === 'upper' ? w.text.toUpperCase() : w.text))
  const limit = width * 0.84
  let size = Math.round((52 * unit * style.font_size) / 100)
  ctx.font = font(size)
  const longest = Math.max(1, ...texts.map((t) => ctx.measureText(t).width))
  size = Math.max(1, Math.floor(size * Math.min(1, limit / longest)))
  ctx.font = font(size)
  const gap = Math.max(ctx.measureText(' ').width, size * (type === 'marker' ? 0.36 : 0.22))
  const lines = []
  texts.forEach((text, i) => {
    if (type === 'solo' && i !== active) return
    const w = ctx.measureText(text).width
    let line = lines.at(-1)
    if (!line || line.width + gap + w > limit) {
      line = { words: [], width: 0 }
      lines.push(line)
    }
    line.words.push({ text, i, w })
    line.width += w + (line.words.length > 1 ? gap : 0)
  })
  ctx.textAlign = 'center'
  ctx.lineJoin = 'round'
  const box = (x, y, w, color, pad) => {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.roundRect(x - w / 2 - pad, y - size * 0.94, w + 2 * pad, size * 1.18, size * 0.16)
    ctx.fill()
  }
  lines.forEach((line, j) => {
    const baseline = (height * style.position_y) / 100 + (j - (lines.length - 1) / 2) * size * 1.25
    if (style.box_enabled && words[line.words[0].i].start <= time)
      box(width / 2, baseline, line.width, '#000b', 16 * unit)
    let x = (width - line.width) / 2
    for (const { text, i, w } of line.words) {
      const mid = x + w / 2
      x += w + gap
      const word = words[i]
      if (time < word.start) continue
      const current = active === i && !style.disable_highlight
      if (custom) {
        ctx.font = font(size)
        const color =
          custom !== 'karaoke' && (current || (type === 'karaoke' && i < active))
            ? style.active_color
            : style.text_color
        drawMotion(ctx, custom, word, time, text, mid, baseline, size, color, style, {
          outline: 6 * style.outline_width * unit,
          box: current && type === 'marker' && custom !== 'highlight',
          glow: current && type === 'glow_pulse' ? 0.34 : 0,
        })
        continue
      }
      const elapsed = Math.max(0, time - word.start)
      const duration = Math.max(0.06, word.end - word.start)
      const [scale, dy, alpha] =
        active === i || type === 'word_slide_in' ? motion(type, elapsed, duration, unit) : [1, 0, 1]
      ctx.save()
      ctx.globalAlpha = alpha
      ctx.font = font(size * scale)
      const color = current || (type === 'karaoke' && i < active) ? style.active_color : style.text_color
      ctx.fillStyle = color
      if (current && type === 'marker') {
        box(mid, baseline + dy, w, style.active_color, size * 0.13)
        ctx.fillStyle = '#fff'
      }
      if (current && type === 'glow_pulse') {
        ctx.shadowBlur = unit * (22 + 14 * Math.sin(Math.PI * Math.min(1, elapsed / duration)))
        ctx.shadowColor = color
      } else {
        ctx.shadowColor = '#000b'
        ctx.shadowOffsetY = 4 * unit
      }
      if (style.outline_width) {
        ctx.strokeStyle = '#000'
        ctx.lineWidth = 6 * style.outline_width * unit
        ctx.strokeText(text, mid, baseline + dy)
        ctx.shadowOffsetY = 0
      }
      ctx.fillText(text, mid, baseline + dy)
      ctx.restore()
    }
  })
}
