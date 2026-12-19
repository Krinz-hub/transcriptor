import { drawMotion, wordMotion } from './motion.js'
// Mirrors src/export/studio_glow.py. All motion is driven by the media clock.
export function studioGlow(ctx, words, key, style, time, font) {
  const { width, height } = ctx.canvas
  const texts = words.map((w) => w.text.replace(/^[.,!?;:…]+|[.,!?;:…]+$/g, '') || w.text)
  const plain =
    !words[key].is_highlight &&
    ((words.length === 1 && texts[0].length < 7) ||
      words.at(-1).end - words[0].start < 0.7 ||
      style.skip_words.split(' ').includes(texts[key].toLowerCase()))
  let first = Math.max(0, key - 2)
  if (key >= 2 && ['no', 'just', 'bas', 'sirf'].includes(texts[key - 2].toLowerCase())) first = key - 1
  const base = (height * 0.039 * style.font_size) / 100
  const body = Math.round(base * (key - first === 1 ? 1.23 : 1))
  const heavy = Math.round(base * style.keyword_scale)
  const anchor = (height * style.position_y) / 100
  const limit = width * 0.84
  function stamp(i, size, x, y, scale, accent = false, cut = false) {
    const elapsed = time - words[i].start
    if (elapsed < 0) return
    const face = accent || cut ? style.keyword_font : style.font_family
    const custom = wordMotion(style, face)
    if (custom) {
      const px = Math.max(1, Math.round(size * scale))
      ctx.font = font(face, px)
      drawMotion(
        ctx,
        custom,
        words[i],
        time,
        texts[i],
        x,
        y,
        px,
        accent ? style.active_color : style.text_color,
        style,
        {
          glow: accent ? style.glow_percent * 0.003 : 0,
        },
      )
      return
    }
    const duration = Math.min(0.22, Math.max(0.065, (words[i].end - words[i].start) * 0.79))
    const ease = 1 - (1 - Math.min(1, elapsed / duration)) ** 3
    const alpha = cut ? 1 : Math.min(1, 0.22 + ease * 1.5)
    if (accent) scale *= 0.93 + 0.07 * ease
    else if (!cut) y += (1 - ease) * size * 0.68 * scale
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    ctx.font = font(face, size)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    ctx.globalAlpha = 1 - Math.pow(1 - alpha, 1 / (accent && style.glow_percent ? 4 : 2))
    ctx.fillStyle = accent ? style.active_color : style.text_color
    ctx.shadowColor = 'rgba(0,0,0,0.92)'
    ctx.shadowBlur = size * scale * 0.15
    ctx.shadowOffsetY = size * scale * 0.055
    ctx.fillText(texts[i], 0, 0)
    ctx.shadowColor = 'rgba(0,0,0,0.66)'
    ctx.shadowBlur = size * scale * 0.06
    ctx.shadowOffsetY = size * scale * 0.025
    ctx.fillText(texts[i], 0, 0)
    if (accent && style.glow_percent) {
      ctx.shadowOffsetY = 0
      ctx.shadowColor = style.active_color
      for (const radius of [0.5, 0.21]) {
        ctx.globalAlpha = (alpha * style.glow_percent) / 100
        ctx.shadowBlur = size * scale * radius
        ctx.fillText(texts[i], 0, 0)
      }
    }
    ctx.restore()
  }
  ctx.save()
  if (plain || time < words[first].start) {
    const active = Math.max(
      0,
      words.findLastIndex((w) => w.start <= time),
    )
    const size = Math.round(base * 1.26)
    ctx.font = font(style.keyword_font, size)
    const scale = Math.min(1, limit / Math.max(1, ctx.measureText(texts[active]).width))
    stamp(active, size, width / 2, anchor + size * 0.35 * scale, scale, false, true)
    ctx.restore()
    return
  }
  const gap = body * 0.2
  ctx.font = font(style.font_family, body)
  const widths = texts.map((t) => ctx.measureText(t).width)
  const span = (indices) =>
    indices.reduce((s, i) => s + widths[i], 0) + Math.max(0, indices.length - 1) * gap
  const ids = words.map((w, i) => i)
  const above = ids.slice(first, key)
  const below = ids.slice(key + 1)
  ctx.font = font(style.keyword_font, heavy)
  const fit = Math.min(
    1,
    limit / Math.max(1, span(above), ctx.measureText(texts[key]).width, span(below)),
  )
  const age = Math.max(0, time - words[key].start)
  const zoom = fit * (0.885 + 0.115 * (1 - (1 - Math.min(1, age / 0.58)) ** 2))
  // A font override replaces the preset zoom only on that face.
  const scale = wordMotion(style, style.font_family) ? fit : zoom
  const accentScale = wordMotion(style, style.keyword_font) ? fit : zoom
  const center = (s) => {
    const y = anchor + heavy * s * (above.length ? 0.66 : !below.length ? 0.34 : 0.07)
    return below.length ? Math.min(y, height * 0.98 - body * s * 1.38) : y
  }
  const baseline = center(scale)
  const clearance = above.some((i) => /[gjpqy]/.test(texts[i])) ? 0.18 : 0
  for (const [indices, y] of [
    [above, baseline - heavy * scale * (0.79 + clearance)],
    [below, baseline + body * scale * 1.12],
  ]) {
    let x = width / 2 - (span(indices) * scale) / 2
    for (const i of indices) {
      stamp(i, body, x + (widths[i] * scale) / 2, y, scale)
      x += (widths[i] + gap) * scale
    }
  }
  stamp(key, heavy, width / 2, center(accentScale), accentScale, true)
  ctx.restore()
}
