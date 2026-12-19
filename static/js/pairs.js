import { drawMotion, wordMotion } from './motion.js'
// The same layout and beat timings are used in src/export/pairs.py.
import { studioGlow } from './studio-glow.js'
const weights = {
  'Inter Tight Medium': 500,
  'Inter Tight ExtraBold': 800,
  'Montserrat Black': 900,
  Inter: 700,
  Montserrat: 800,
  'Playfair Display': 700,
  'Helvetica Now': 800,
}
function font(name, size) {
  const family = posterFaces.has(name)
    ? 'Poster ' + name
    : name.startsWith('Inter Tight ')
      ? 'Inter Tight'
      : ['Tinos', 'Times New Roman MT'].includes(name)
        ? 'Editorial'
        : name === 'Montserrat Black'
          ? 'Montserrat'
          : name
  return (weights[name] || 400) + ' ' + Math.round(size) + 'px "' + family + '"'
}
// A local commercial face never leaves the browser. Python renders with
// the same packaged substitutes as the preview in server-backed projects.
const posterFaces = new Map([
  ['Open Sauce Sans', ['OpenSauceSans', 'Open Sauce Sans']],
  ['Peace Sans', ['PeaceSans', 'Peace Sans']],
  ['Tempting', ['Italianno', 'Italianno', ['Tempting', 'Tempting Regular']]],
  [
    'Recoleta',
    ['DMSerifDisplay', 'DM Serif Display', ['Recoleta Regular', 'Recoleta-Regular', 'Recoleta']],
  ],
  ['Berthold', ['LilitaOne', 'Lilita One', ['Berthold', 'Berthold Regular', 'Berthold Bold']]],
  [
    'Proxima Nova Condensed',
    [
      'RobotoCondensed',
      'Roboto Condensed Bold',
      ['Proxima Nova Condensed Bold', 'ProximaNovaCond-Bold', 'Proxima Nova Condensed'],
    ],
  ],
  ['Sailors', ['BebasNeue', 'Bebas Neue', ['Sailors', 'Sailors Regular', 'Sailors Condensed']]],
  [
    'Avant Garde Gothic',
    [
      'Poppins',
      'Poppins Bold',
      [
        'ITC Avant Garde Gothic Bold',
        'ITC Avant Garde Gothic Pro Bold',
        'AvantGardeITCbyBT-Demi',
        'Avant Garde Gothic',
      ],
    ],
  ],
  [
    'Cooper BT',
    [
      'Caprasimo',
      'Caprasimo',
      ['Cooper Black BT', 'CooperBlackBT-Regular', 'Cooper Blk BT', 'Cooper BT'],
    ],
  ],
  [
    'Citadel Script',
    ['PinyonScript', 'Pinyon Script', ['Citadel Script', 'CitadelScript', 'Citadel Script Regular']],
  ],
  [
    'Helvetica Now',
    [
      'InterTight',
      'Inter Tight ExtraBold',
      [
        'Helvetica Now Display Bold',
        'HelveticaNowDisplay-Bold',
        'Helvetica Now Text Bold',
        'Helvetica Now Bold',
        'Helvetica Now',
      ],
    ],
  ],
])
const loadedFaces = new Map()
async function registerPosterFace(name) {
  const [file, substitute, local = []] = posterFaces.get(name)
  const family = 'Poster ' + name
  const options = { weight: String(weights[name] || 400) }
  if (local.length && document.body.dataset.mode === 'device') {
    try {
      const installed = new FontFace(family, local.map((n) => 'local("' + n + '")').join(','), options)
      document.fonts.add(await installed.load())
      return name
    } catch {
      // The face may be missing or local font access restricted.
    }
  }
  const bundled = new FontFace(family, 'url("/media/fonts/' + file + '.woff2")', options)
  document.fonts.add(await bundled.load())
  return substitute
}
function loadFace(name) {
  if (!posterFaces.has(name)) return document.fonts.load(font(name, 40)).then(() => name)
  if (!loadedFaces.has(name)) {
    loadedFaces.set(
      name,
      registerPosterFace(name).catch((error) => {
        loadedFaces.delete(name)
        throw error
      }),
    )
  }
  return loadedFaces.get(name)
}
export const loadPair = (style) => Promise.all([style.font_family, style.keyword_font].map(loadFace))

export function focusIndex(words, style) {
  const manual = words.findIndex((w) => w.is_highlight === true)
  if (manual >= 0) return manual
  const skip = new Set(
    (style.skip_words || 'a an the of is to in on and hai hain ka ke ki mein ko se').split(' '),
  )
  const index = words.findLastIndex((w) => {
    const token = w.text.toLowerCase().replace(/[^a-z0-9]/g, '')
    return token && !skip.has(token)
  })
  return index >= 0 ? index : words.length - 1
}

export function paintPair(ctx, block, style, time) {
  const { width, height } = ctx.canvas
  const words = block.words.filter((w) => w.type !== 'spacing')
  if (!words.length) return
  const key = focusIndex(words, style)
  const mode = style.animation
  if (mode === 'studio_glow') return studioGlow(ctx, words, key, style, time, font)
  const stacked = ['slam', 'echo', 'drift', 'shine'].includes(mode)
  const gap = style.poster ? 0.17 : mode === 'shine' ? 0.04 : 0.29
  const cap = width * 0.84
  const items = words.map((word, i) => {
    const hero = i === key
    const face = hero ? style.keyword_font : style.font_family
    const upper =
      ['Anton', 'Bebas Neue', 'Sailors', 'Berthold'].includes(face) || (hero && mode === 'tape')
    return { word, hero, face, text: upper ? word.text.toUpperCase() : word.text }
  })
  let size = (height * 0.044 * style.font_size) / 100
  ctx.textAlign = 'center'
  const lines = [items]
  const measure = () => {
    for (const item of items) {
      item.px = Math.max(1, Math.round(size * (item.hero ? style.keyword_scale : 1)))
      ctx.font = font(item.face, item.px)
      const metrics = ctx.measureText(item.text)
      item.width = metrics.width
      if (style.poster) {
        // Allow for swashes outside the advance width of a script face.
        item.width = Math.max(
          item.width,
          2 * metrics.actualBoundingBoxLeft,
          2 * metrics.actualBoundingBoxRight,
        )
        item.above = metrics.actualBoundingBoxAscent
        item.below = metrics.actualBoundingBoxDescent
      }
    }
    for (const line of lines) {
      line.width = line.reduce((s, m) => s + m.width, 0) + (line.length - 1) * size * 0.28
      line.height = Math.max(...line.map((m) => m.px)) * 0.94
      if (style.poster) {
        line.ascent = Math.max(...line.map((m) => m.above))
        line.height = line.ascent + Math.max(0, ...line.map((m) => m.below))
      }
    }
  }
  measure()
  if (items.length > 1 && (stacked || lines[0].width > cap)) {
    // Separate the display word without changing spoken order.
    const split = key === 0 ? 1 : key
    lines.splice(0, 1, items.slice(0, split), items.slice(split))
    measure()
  }
  const maxWidth = Math.max(...lines.map((l) => l.width))
  if (maxWidth > cap) {
    size *= cap / maxWidth
    measure()
  }
  const total = lines.reduce((h, l) => h + l.height, 0) + (lines.length - 1) * gap * size
  let y = Math.min(
    height * 0.95 - total,
    Math.max(height * 0.05, (height * style.position_y) / 100 - total / 2),
  )
  ctx.lineJoin = 'round'
  const beat = (start, duration) => Math.max(0, Math.min(1, (time - start) / duration))
  for (const line of lines) {
    let x = (width - line.width) / 2
    const baseline = y + (line.ascent ?? line.height * 0.84)
    for (const { word, hero, face, text, px, width: w } of line) {
      const mid = x + w / 2
      x += w + size * 0.28
      // Reserve the final width before revealing each word so earlier words stay put.
      if (time < word.start) continue
      const custom = wordMotion(style, face)
      if (custom) {
        ctx.font = font(face, px)
        drawMotion(
          ctx,
          custom,
          word,
          time,
          text,
          mid,
          baseline,
          px,
          hero ? style.active_color : style.text_color,
          style,
          {
            outline: Math.max(1, px * (style.poster ? 0.018 : 0.045)),
            box: hero && mode === 'tape' && custom !== 'highlight',
          },
        )
        continue
      }
      const t = beat(word.start, Math.max(0.065, Math.min(0.24, (word.end - word.start) * 0.78)))
      const ease = 1 - (1 - t) ** 3
      const phrase = 1 - (1 - beat(word.start, Math.min(0.32, (word.end - word.start) * 0.8))) ** 3
      let dy = 0,
        scale = 1,
        alpha = 1
      if (mode === 'lift') {
        alpha = 0.12 + 0.88 * ease
        dy = 0.32 * px * (1 - ease)
      }
      if (mode === 'slam') {
        alpha = 0.12 + 0.88 * ease
        dy = 0.23 * px * (1 - ease)
        scale = hero ? 0.68 + 0.32 * ease + 0.12 * Math.sin(Math.PI * t) : 1
      }
      if (mode === 'drift') {
        alpha = 0.16 + 0.84 * phrase
        dy = (hero ? 1 : -1) * size * 0.28 * (1 - phrase)
      }
      if (mode === 'echo' || mode === 'ink' || mode === 'tape' || mode === 'shine') {
        dy = px * (hero ? 0.23 : 0.32) * (1 - ease)
        scale = 0.84 + 0.16 * ease + 0.045 * Math.sin(Math.PI * t)
        alpha = 0.45 + 0.55 * ease
      }
      ctx.save()
      ctx.globalAlpha = alpha
      ctx.font = font(face, px * scale)
      const color = hero ? style.active_color : style.text_color
      const textY = baseline + dy
      if (mode === 'shine' && hero) {
        const sweep = beat(word.start, Math.min(0.58, Math.max(0.15, (word.end - word.start) * 1.15)))
        shine(ctx, text, mid, textY, px * scale, w * scale, color, sweep, style.glow_percent / 100)
        ctx.restore()
        continue
      }
      if (mode === 'echo' && t < 1) {
        ctx.strokeStyle = style.active_color
        ctx.lineWidth = Math.max(1, px * 0.036)
        for (let n = hero ? 2 : 1; n >= 1; n--) {
          ctx.globalAlpha = ((1 - t) * (hero ? 0.65 : 0.48)) / n
          ctx.strokeText(text, mid, textY + n * px * 0.18 * (1 - t))
        }
        ctx.globalAlpha = alpha
      }
      if (mode === 'ink' && hero && t > 0) {
        ctx.strokeStyle = color
        ctx.lineWidth = Math.max(1, px * 0.047)
        ctx.lineCap = 'round'
        ctx.beginPath()
        for (let i = 0; i <= 24; i++) {
          const u = (ease * i) / 24
          ctx.lineTo(mid - w / 2 + w * u, baseline + px * (0.17 - 0.07 * Math.sin(Math.PI * u)))
        }
        ctx.stroke()
      }
      ctx.lineWidth = Math.max(1, px * (style.poster ? 0.018 : 0.045))
      ctx.strokeStyle = '#101014a8'
      ctx.shadowColor = '#000c'
      ctx.shadowBlur = px * 0.09
      ctx.shadowOffsetY = px * 0.045
      ctx.strokeText(text, mid, textY)
      ctx.fillStyle = mode === 'tape' ? '#fff' : color
      ctx.fillText(text, mid, textY)
      if (mode === 'tape' && hero && t > 0) {
        ctx.shadowColor = 'transparent'
        const pad = px * 0.11
        ctx.fillStyle = color
        ctx.fillRect(mid - w / 2 - pad, baseline - 0.87 * px, (w + 2 * pad) * ease, 1.04 * px)
        ctx.beginPath()
        ctx.rect(mid - w / 2 - pad, 0, (w + 2 * pad) * ease, height)
        ctx.clip()
        ctx.fillStyle = '#121217'
        ctx.fillText(text, mid, textY)
      }
      ctx.restore()
    }
    y += line.height + gap * size
  }
}

function shine(ctx, text, x, y, px, width, color, sweep, glow) {
  // Two halos keep the letter interiors solid. Clip the moving reflection to the glyphs.
  const power = glow * (0.84 + 0.16 * Math.sin(Math.PI * sweep))
  ctx.fillStyle = color
  ctx.shadowColor = color
  for (const radius of [0.48, 0.17]) {
    ctx.shadowBlur = px * radius
    ctx.globalAlpha = power
    ctx.fillText(text, x, y)
  }
  ctx.shadowBlur = 0
  ctx.globalAlpha = 1
  ctx.fillText(text, x, y)
  const sheen = ctx.createLinearGradient(x, y - px * 0.8, x, y)
  sheen.addColorStop(0, '#ffffff58')
  sheen.addColorStop(0.68, '#ffffff00')
  ctx.fillStyle = sheen
  ctx.fillText(text, x, y)
  const center = x + (sweep - 0.5) * (width + px * 1.32)
  const half = px * 0.41
  const g = ctx.createLinearGradient(center - half, y - 0.45 * px, center + half, y - 0.25 * px)
  g.addColorStop(0, '#ffffff00')
  g.addColorStop(0.43, '#ffffff4d')
  g.addColorStop(0.5, '#ffffffb8')
  g.addColorStop(0.6, '#ffffff4d')
  g.addColorStop(1, '#ffffff00')
  ctx.fillStyle = g
  ctx.fillText(text, x, y)
  ctx.strokeStyle = '#ffffff44'
  ctx.lineWidth = Math.max(0.65, px * 0.009)
  ctx.strokeText(text, x, y)
}

// Render actual preset motion on the gallery tiles as well as the editor.
export function presetTile(button, preset, style, paint) {
  const canvas = document.createElement('canvas')
  canvas.width = 480
  canvas.height = 540
  button.querySelector('.example').replaceWith(canvas)
  const words = preset.sample
    .split(' ')
    .map((text, i) => ({ text, start: i * 0.38, end: (i + 1) * 0.38 }))
  const block = { words, start: 0, end: words.at(-1).end }
  const draw = (time) => {
    paint(
      canvas,
      block,
      {
        ...style,
        font_size: preset.poster
          ? preset.id === 'citadel'
            ? 320
            : 245
          : preset.keyword
            ? 215
            : preset.upper
              ? 245
              : 186,
        position_y: preset.poster ? 58 : preset.id === 'studio' ? 61 : 70,
      },
      time,
    )
  }
  let frame
  const reset = () => {
    cancelAnimationFrame(frame)
    draw(block.end)
  }
  reset()
  const loaded = preset.keyword ? loadPair(style) : document.fonts.load(font(style.font_family, 40))
  loaded
    .then((faces) => {
      if (preset.poster && (faces[0] !== preset.font || faces[1] !== preset.keyword)) {
        button.title = preset.font + ' + ' + preset.keyword + '\nUsing ' + faces.join(' + ')
      }
      reset()
    })
    .catch(() => {
      button.title = 'Font unavailable. Reload to retry.'
    })
  button.onpointerenter = button.onfocus = () => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    cancelAnimationFrame(frame)
    const start = performance.now()
    function tick(now) {
      if (!button.isConnected || !button.getClientRects().length) return reset()
      draw(((now - start) / 1000) % (block.end + 0.45))
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
  }
  button.onpointerleave = button.onblur = reset
}
