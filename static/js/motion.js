// Layout belongs to the preset. Motion belongs to the project and to the
// font that actually draws the word (including short Studio Glow cuts).
export const effects = {
  pop: 'Pop',
  bounce: 'Bounce',
  spring: 'Spring',
  slam: 'Slam',
  zoom_in: 'Zoom in',
  zoom_out: 'Zoom out',
  rise: 'Rise',
  drop: 'Drop',
  left: 'Slide left',
  right: 'Slide right',
  tilt: 'Tilt',
  flip: 'Flip',
  shake: 'Shake',
  stretch: 'Stretch',
  fade: 'Fade',
  blur: 'Blur in',
  typewriter: 'Typewriter',
  wipe: 'Wipe',
  echo: 'Echo',
  glow: 'Glow pulse',
  highlight: 'Highlight',
  karaoke: 'Karaoke',
  underline: 'Underline',
  glitch: 'Glitch',
}
export function wordMotion(style, face) {
  const name = style.font_motions?.[face] ?? style.word_motion
  return name === 'off' || Object.hasOwn(effects, name) ? name : null
}

export function setMotion(style, face, effect) {
  if (!face) {
    delete style.font_motions
    if (effect === 'preset') delete style.word_motion
    else style.word_motion = effect
  } else {
    const overrides = { ...style.font_motions }
    if (effect === 'inherit') delete overrides[face]
    else overrides[face] = effect
    if (Object.keys(overrides).length) style.font_motions = overrides
    else delete style.font_motions
  }
}

// The same curves drive the canvas, picker and video export. Distances
// are in em. A seek to a frame gives the same result as playing to it.
export function motionFrame(effect, word, time) {
  const age = time - word.start
  if (age < 0) return null
  const duration = Math.max(0.04, word.end - word.start)
  const span = effect === 'karaoke' ? duration : Math.min(0.36, duration * 0.86)
  const t = Math.min(1, age / span)
  const rest = 1 - t,
    decay = rest ** 3,
    wave = Math.sin(Math.PI * t)
  let x = 0,
    y = 0,
    sx = 1,
    sy = 1,
    angle = 0,
    alpha = 1
  switch (effect) {
    case 'pop':
      sx = sy = 1 - 0.36 * decay + 0.15 * wave
      break
    case 'bounce':
      y = -0.39 * Math.abs(Math.sin(2 * Math.PI * t)) * rest
      break
    case 'spring':
      sx = sy = 1 - 0.43 * Math.cos(3 * Math.PI * t) * rest ** 2
      break
    case 'slam':
      y = -0.38 * decay + 0.09 * wave
      sx = sy = 1 + 0.18 * decay - 0.08 * wave
      break
    case 'zoom_in':
      sx = sy = 1 - 0.64 * rest ** 2
      break
    case 'zoom_out':
      sx = sy = 1 + 0.18 * rest ** 2
      alpha = 1 - 0.65 * decay
      break
    case 'rise':
      y = 0.53 * decay
      alpha = 1 - 0.82 * decay
      break
    case 'drop':
      y = -0.58 * decay
      alpha = 1 - 0.82 * decay
      break
    case 'left':
    case 'right':
      x = (effect === 'left' ? 1 : -1) * 0.64 * decay
      alpha = 1 - 0.8 * decay
      break
    case 'tilt':
      angle = -10 * decay + 2 * wave
      sx = sy = 1 - 0.24 * decay
      break
    case 'flip':
      sy = 1 - 0.85 * decay + 0.12 * wave
      break
    case 'shake':
      x = 0.13 * Math.sin(t * 6 * Math.PI) * rest
      break
    case 'stretch':
      sx = 1 - 0.48 * decay
      sy = 1 + 0.27 * decay
      break
    case 'fade':
      alpha = 0.12 + 0.88 * t
      break
    case 'blur':
      alpha = 1 - 0.6 * decay
      break
    case 'echo':
      y = 0.22 * decay
      break
    case 'glow':
      sx = sy = 1 + 0.05 * wave
      break
    case 'glitch':
      x = 0.07 * Math.sin(t * 8 * Math.PI) * rest
      break
  }
  return { t, x, y, sx, sy, angle, alpha }
}

export function drawMotion(ctx, effect, word, time, text, mid, baseline, px, color, style, opts = {}) {
  const state = motionFrame(effect, word, time)
  if (!state) return
  const { t, x, y, sx, sy, angle, alpha } = state
  const width = ctx.measureText(text).width
  const accent = style.active_color
  const contrast = accent.toLowerCase() === color.toLowerCase() ? style.text_color : accent
  const ink = contrast.toLowerCase() === color.toLowerCase() ? '#ffca55' : contrast
  const highlight = effect === 'highlight' && time < word.end
  ctx.save()
  ctx.translate(mid + x * px, baseline + (y - 0.35) * px)
  ctx.rotate((angle * Math.PI) / 180)
  ctx.scale(sx, sy)
  ctx.translate(0, px * 0.35)
  ctx.globalAlpha = alpha
  ctx.textAlign = 'center'
  ctx.textBaseline = 'alphabetic'
  if (effect === 'wipe' || effect === 'typewriter') {
    const chars = Array.from(text)
    const progress =
      effect === 'wipe'
        ? Math.max(0.04, t)
        : Math.min(1, (1 + Math.floor(chars.length * t)) / chars.length)
    if (progress < 1) {
      const reveal =
        effect === 'wipe'
          ? width * progress
          : ctx.measureText(chars.slice(0, Math.round(progress * chars.length)).join('')).width
      ctx.beginPath()
      ctx.rect(-width / 2 - px, -px * 2, px + reveal, px * 4)
      ctx.clip()
    }
  }
  if (effect === 'echo' || effect === 'glitch') {
    ctx.globalAlpha = alpha * (1 - t) * 0.68
    if (effect === 'echo') {
      ctx.strokeStyle = ink
      ctx.lineWidth = Math.max(1, 0.028 * px)
      for (const n of [1, 2]) ctx.strokeText(text, 0, n * 0.15 * px * (1 - t))
    } else {
      const shift = px * 0.11 * (1 - t)
      ctx.fillStyle = '#ff3567'
      ctx.fillText(text, -shift, -shift * 0.25)
      ctx.fillStyle = '#39eeff'
      ctx.fillText(text, shift, shift * 0.25)
    }
    ctx.globalAlpha = alpha
  }
  if (highlight || opts.box) {
    ctx.fillStyle = accent
    ctx.beginPath()
    ctx.roundRect(-width / 2 - px * 0.1, -px * 0.9, width + px * 0.2, px * 1.16, px * 0.1)
    ctx.fill()
    const rgb = parseInt(accent.slice(1), 16)
    color =
      (rgb >> 16) * 0.299 + ((rgb >> 8) & 255) * 0.587 + (rgb & 255) * 0.114 > 145
        ? '#101014'
        : '#ffffff'
  }
  if (effect === 'blur' && t < 1) ctx.filter = 'blur(' + px * 0.105 * (1 - t) ** 2 + 'px)'
  const glow = effect === 'glow' && t < 1 ? 0.45 * Math.sin(Math.PI * t) : 0
  ctx.shadowColor = glow || opts.glow ? color : '#000d'
  ctx.shadowBlur = px * (glow + (opts.glow || 0.075))
  ctx.shadowOffsetY = glow || opts.glow ? 0 : px * 0.045
  if (opts.outline) {
    ctx.lineWidth = opts.outline
    ctx.strokeStyle = '#101014b8'
    ctx.strokeText(text, 0, 0)
  }
  ctx.fillStyle = color
  ctx.fillText(text, 0, 0)
  ctx.shadowColor = 'transparent'
  if (effect === 'karaoke' || effect === 'underline') {
    ctx.fillStyle = ink
    if (effect === 'underline') ctx.fillRect(-width / 2, 0.15 * px, width * t, px * 0.055)
    else {
      ctx.beginPath()
      ctx.rect(-width / 2 - px, -px * 2, px + width * t, px * 4)
      ctx.clip()
      ctx.fillText(text, 0, 0)
    }
  }
  ctx.restore()
}
