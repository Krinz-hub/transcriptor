import { spellingKey, readSpellings, correctBlocks, needsReview } from './spelling.js'
import { blockIndex, editWords, retimeWords } from './timing.js'
import { presetTile, loadPair, focusIndex } from './pairs.js'
import { icon } from './icons.js'
import { presets, styleFor } from './panels/templates.js'
import { soundPanel } from './sounds.js'
import { animationPanel } from './panels/animate.js'
import { paint } from './canvas.js'

const $ = (id) => document.getElementById(id)
const video = document.querySelector('video')
const canvas = document.querySelector('#frame canvas')
const clock = (seconds) =>
  [Math.floor(seconds / 60), Math.floor(seconds % 60)].map((n) => String(n).padStart(2, '0')).join(':')
const uid = () => Array.from(crypto.getRandomValues(new Uint32Array(4)), (x) => x.toString(16)).join('-')
const api = '/api/projects'
const modal = $('modal')
const sounds = soundPanel(video, () => project, changed, warn)
const animations = animationPanel(() => project, changed, warn)
const initialStyle = new URLSearchParams(location.search).get('style')
let project,
  selected = presets.find((p) => p.id === initialStyle) || presets[0],
  toastTimer,
  busy = false
const device = document.body.dataset.mode === 'device'
const hosted = document.body.dataset.mode === 'hosted'
const modelKey = device ? 'device-model' : 'model'
let model = localStorage.getItem(modelKey) || (device ? 'smart' : 'small')
let controller
if (hosted && !['tiny', 'small'].includes(model)) model = 'small'

document.querySelectorAll('[data-icon]').forEach((el) => (el.innerHTML = icon(el.dataset.icon)))
const wave = $('wave')
wave.innerHTML = Array.from({ length: 167 }, (_, i) => {
  const x = i * 6 + 2,
    d = Math.abs(x - 500)
  const amplitude = 5 + 52 * Math.exp(-(((d - 139) / 75) ** 2)) + 31 * Math.exp(-(((d - 265) / 53) ** 2))
  const h = 1.5 + amplitude * (0.1 + 0.9 * Math.sin(i * 13.76 + Math.sin(i * 3.6)) ** 2)
  return `<path d="M${x} ${75 - h}v${2 * h}" stroke="#ff663d" stroke-opacity="${0.2 + (0.64 * h) / 60}" stroke-width="3" stroke-linecap="round"/>`
}).join('')

function tiles(container, items) {
  container.replaceChildren()
  items.forEach((p, index) => {
    const button = document.createElement('button')
    button.className = 'tile'
    button.dataset.id = p.id
    button.setAttribute('aria-label', p.name)
    const n = index % 6
    button.style.setProperty('--pos', [2.8, 50, 97.2][n % 3] + '% ' + (n < 3 ? 0.5 : 99.5) + '%')
    button.style.setProperty('--color', p.color)
    button.innerHTML = `<span class="photo"><i>${icon('check')}</i><span class="example"></span></span>${p.name}`
    if (p.keyword) button.title = pairName(p.font, p.keyword)
    presetTile(button, p, styleFor(p), paint)
    button.onclick = () => {
      if (container === $('gallery')) selected = p
      else {
        const next = styleFor(p)
        // Keep project motion settings attached to their original faces.
        if (project.style.word_motion) next.word_motion = project.style.word_motion
        if (project.style.font_motions) next.font_motions = project.style.font_motions
        const oldDefault = project.style.template_id === 'studio' ? 54 : 74
        if (project.style.position_y !== oldDefault) next.position_y = project.style.position_y
        project.style = next
        syncStyle()
        changed()
      }
      mark(container, p.id)
    }
    container.append(button)
  })
  mark(container, container === $('gallery') ? selected.id : project.style.template_id)
}
function mark(container, id) {
  for (const b of container.children) b.setAttribute('aria-pressed', b.dataset.id === id)
}
function pairName(body, keyword) {
  if (body === 'Inter Tight Medium') return 'Inter Tight · Medium + ExtraBold'
  return body + ' + ' + (['Tinos', 'Times New Roman MT'].includes(keyword) ? 'Tinos Italic' : keyword)
}

function collections(control, container, initial) {
  const groups = ['Font pairs', 'Posters', 'Essentials', 'Effects']
  const categories = [
    presets.filter((p) => p.keyword && !p.poster),
    presets.filter((p) => p.poster),
    presets.filter((p) => !p.keyword).slice(0, 6),
    presets.filter((p) => !p.keyword).slice(6),
  ]
  control.replaceChildren()
  function display(page) {
    tiles(container, categories[page])
    for (const [index, button] of Array.from(control.children).entries()) {
      button.setAttribute('aria-pressed', page === index)
    }
  }
  groups.forEach((label, index) => {
    const button = document.createElement('button')
    button.textContent = label
    button.onclick = () => display(index)
    control.append(button)
  })
  display(
    Math.max(
      0,
      categories.findIndex((group) => group.some((p) => p.id === initial)),
    ),
  )
}
function gallery() {
  if (!$('gallery').childElementCount) collections($('collections'), $('gallery'), selected.id)
}

function warn(error) {
  clearTimeout(toastTimer)
  $('toast').textContent = String(error.message || error).slice(0, 260)
  $('toast').hidden = false
  toastTimer = setTimeout(() => ($('toast').hidden = true), 6000)
}
function dialog(title, html) {
  $('title').textContent = title
  $('content').innerHTML = html
  $('close').hidden = busy
  if (!modal.open) modal.showModal()
}
$('close').onclick = () => modal.close()
modal.oncancel = (e) => {
  if (busy) e.preventDefault()
}
async function request(url, options = {}, binary = false) {
  if (device)
    return (await import('./device.js')).deviceRequest(url, { ...options, signal: controller?.signal })
  const response = await fetch(url, options)
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'Request failed')
  return binary ? response : response.json()
}
const json = (data, method = 'POST') => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})
async function run(title, task) {
  if (busy) return
  busy = true
  video.pause()
  const id = uid()
  dialog(title, '<progress max="100"></progress><p>Preparing…</p>')
  const progress = $('content').querySelector('progress')
  const detail = $('content').querySelector('p')
  if (device && ['Generating captions', 'Regenerating captions'].includes(title)) {
    controller = new AbortController()
    const cancel = document.createElement('button')
    cancel.textContent = 'Cancel transcription'
    cancel.onclick = () => controller.abort()
    $('content').append(cancel)
  }
  const timer = setInterval(
    async () => {
      try {
        const state = await request('/api/jobs/' + id)
        if (state.percent != null) progress.value = state.percent
        if (state.detail) detail.textContent = state.detail
      } catch {
        /* A missed progress update should not cancel the job. */
      }
    },
    device ? 100 : 650,
  )
  try {
    await task(id)
  } catch (e) {
    if (e.name !== 'AbortError') warn(e)
  } finally {
    controller = null
    clearInterval(timer)
    busy = false
    modal.close()
  }
}
function options() {
  if (device)
    return '<label>On-device model<select id="model"><option value="smart">Auto · Smaller for English</option><option value="small">Whisper Small · Higher accuracy</option></select></label><p>Auto starts with Tiny for English and switches to Small for Hindi. Choose Hinglish before adding a file to load only Small. Both run on your device.</p>'
  if (hosted)
    return '<label>Whisper model<select id="model"><option value="tiny">Tiny · Fastest</option><option value="small">Small · Balanced</option></select></label>'
  return '<label>Whisper model<select id="model"><option value="tiny">Tiny · Fastest</option><option value="small">Small · Balanced</option><option value="large-v3-turbo">Turbo · Higher accuracy</option><option value="large-v3">Large · Full size</option></select></label><p>Models download on first use. After that, transcription runs offline.</p>'
}
$('settings').onclick = () => {
  const dictionary =
    '<div class="dictionary"><label for="spellings">Saved spellings</label><textarea rows="4" id="spellings" maxlength="5000" placeholder="yutub = YouTube"></textarea><p>One correction per line. Applies to new and regenerated captions in this browser. Delete a line to forget it.</p></div>'
  dialog(
    'Transcription settings',
    options() + dictionary + '<button class="primary">Save settings</button>',
  )
  $('spellings').value = localStorage.getItem(spellingKey) || ''
  $('model').value = model
  $('content').querySelector('button').onclick = () => {
    try {
      readSpellings($('spellings').value)
      localStorage.setItem(spellingKey, $('spellings').value)
    } catch (e) {
      $('spellings').setCustomValidity(e.message)
      $('spellings').reportValidity()
      $('spellings').oninput = () => $('spellings').setCustomValidity('')
      return
    }
    model = $('model').value
    localStorage.setItem(modelKey, model)
    modal.close()
  }
}
$('projects').onclick = async () => {
  try {
    const projects = await request(api)
    dialog(
      'My projects',
      projects.length ? '' : '<p>Your videos will appear here after transcription.</p>',
    )
    for (const item of projects) {
      const row = document.createElement('div')
      row.className = 'row'
      row.innerHTML = `<button class="project"></button><span>${clock(item.duration)}</span><button class="icon" aria-label="Delete project">${icon('trash')}</button>`
      row.firstChild.textContent = item.name
      row.firstChild.onclick = () => {
        modal.close()
        location.hash = item.id
      }
      row.lastChild.onclick = () => {
        dialog('Delete project?', '<p></p><button class="primary">Delete project</button>')
        $('content').firstChild.textContent =
          'Remove “' + item.name + '” and its local media copy? Your original file is safe.'
        $('content').lastChild.onclick = async () => {
          try {
            await request(api + '/' + item.id, { method: 'DELETE' })
            $('projects').click()
          } catch (e) {
            modal.close()
            warn(e)
          }
        }
      }
      $('content').append(row)
    }
  } catch (e) {
    warn(e)
  }
}
let created
function create(file) {
  run(file ? 'Generating captions' : 'Opening sample', async (job_id) => {
    let p
    if (file) {
      const body = new FormData()
      for (const [k, v] of Object.entries({
        file,
        language: $('language').value,
        model_name: model,
        job_id,
      }))
        body.append(k, v)
      p = await request(api + '/upload', { method: 'POST', body })
      if (!device && localStorage.getItem(spellingKey)) {
        p.caption_blocks = correctBlocks(
          p.caption_blocks,
          readSpellings(localStorage.getItem(spellingKey)),
        )
        await request(
          api + '/' + p.id,
          json(
            { caption_blocks: p.caption_blocks, raw_words: p.caption_blocks.flatMap((b) => b.words) },
            'PUT',
          ),
        )
      }
    } else p = await request(api + '/sample', { method: 'POST' })
    if (p.style.template_id !== selected.id) {
      p.style = styleFor(selected)
      await request(api + '/' + p.id, json({ style: p.style }, 'PUT'))
    }
    created = p
    location.hash = p.id
  })
}
$('drop').onclick = (e) => {
  if (!e.target.closest('#sample, input')) $('file').click()
}
$('file').onchange = (e) => {
  if (e.target.files.length) create(e.target.files[0])
  e.target.value = ''
}
$('sample').onclick = () => create()
$('drop').ondragover = (e) => {
  e.preventDefault()
  $('drop').classList.add('drag')
}
$('drop').ondragleave = () => $('drop').classList.remove('drag')
$('drop').ondrop = (e) => {
  e.preventDefault()
  $('drop').classList.remove('drag')
  if (e.dataTransfer.files.length) create(e.dataTransfer.files[0])
}

let saveTimer,
  dirty = false,
  pending = Promise.resolve()
function changed() {
  sounds.sync()
  draw()
  dirty = true
  $('saved').textContent = 'Saving…'
  clearTimeout(saveTimer)
  saveTimer = setTimeout(() => flush().catch(warn), 400)
}
function flush() {
  clearTimeout(saveTimer)
  if (!dirty) return pending
  dirty = false
  const p = project
  const { name, caption_blocks, style, aspect_ratio, settings } = p
  const payload = json(
    {
      name,
      caption_blocks,
      style,
      aspect_ratio,
      settings,
      sfx_track: p.sfx_track,
      raw_words: caption_blocks.flatMap((b) => b.words),
    },
    'PUT',
  )
  pending = pending
    .catch(() => {})
    .then(() => request(api + '/' + p.id, payload))
    .then(() => {
      if (project === p && !dirty) $('saved').textContent = 'Saved'
    })
    .catch((e) => {
      if (project === p) {
        dirty = true
        $('saved').textContent = 'Save failed'
      }
      throw e
    })
  return pending
}
window.onbeforeunload = (e) => {
  if (dirty || $('saved').textContent === 'Saving…') e.preventDefault()
}
let frame, active
function draw() {
  if (!project) return
  const t = video.currentTime
  $('time').textContent = clock(t)
  $('seek').value = t
  const blocks = project.caption_blocks
  const index = blockIndex(blocks, t)
  const b = blocks[index]
  const row = b && $('blocks').children[index]
  if (row !== active) {
    active?.classList.remove('active')
    active = row
    active?.classList.add('active')
    if (active && !video.paused && !document.activeElement.matches('textarea')) {
      const panel = $('blocks')
      const y = active.getBoundingClientRect().top - panel.getBoundingClientRect().top + panel.scrollTop
      if (y < panel.scrollTop || y + active.offsetHeight > panel.scrollTop + panel.clientHeight)
        panel.scrollTop = y - 60
    }
  }
  paint(canvas, b, project.style, t)
}
function playFrame() {
  sounds.tick()
  draw()
  if (!video.paused) frame = requestAnimationFrame(playFrame)
}
video.onplay = () => {
  $('play').innerHTML = icon('pause')
  playFrame()
}
video.onpause = () => {
  $('play').innerHTML = icon('play')
  cancelAnimationFrame(frame)
  draw()
}
video.onseeked = draw
video.onerror = () => {
  if (project) warn('Unable to play this media file. Check the original video.')
}
$('play').onclick = $('frame').onclick = () => (video.paused ? video.play().catch(warn) : video.pause())
$('mute').onclick = () => {
  video.muted = !video.muted
  $('mute').innerHTML = icon(video.muted ? 'mute' : 'volume')
}
$('seek').oninput = (e) => {
  video.currentTime = +e.target.value
  draw()
}
document.onkeydown = (e) => {
  if (
    project &&
    !modal.open &&
    e.code === 'Space' &&
    !e.target.closest('button,textarea,select,input,a')
  ) {
    e.preventDefault()
    $('play').click()
  }
}
function syncStyle() {
  const s = project.style
  for (const k of ['font_size', 'position_y', 'active_color', 'glow_percent']) $(k).value = s[k]
  $('glow_percent').parentElement.hidden = !['shine', 'studio_glow'].includes(s.animation)
  $('group').value = project.settings.words_per_line
  $('ratio').value = project.aspect_ratio
  const [w, h] = project.aspect_ratio.split(':').map(Number)
  $('frame').style.setProperty('--ratio', w / h)
  canvas.width = Math.round((1080 * w) / Math.min(w, h))
  canvas.height = Math.round((1080 * h) / Math.min(w, h))
  $('pairName').textContent = s.keyword_scale ? pairName(s.font_family, s.keyword_font) : s.font_family
  if (s.keyword_scale)
    loadPair(s)
      .then((faces) => {
        if (project?.style !== s) return
        if (s.poster && (faces[0] !== s.font_family || faces[1] !== s.keyword_font)) {
          const actual = document.createElement('small')
          actual.textContent = 'Using ' + faces.join(' + ')
          $('pairName').replaceChildren(pairName(s.font_family, s.keyword_font), actual)
        }
        draw()
      })
      .catch(warn)
  else
    document.fonts
      .load(s.italic ? '40px Editorial' : s.font_family === 'Anton' ? '40px Anton' : '700 40px Inter')
      .then(draw)
  draw()
}
for (const k of ['font_size', 'position_y', 'active_color', 'glow_percent'])
  $(k).oninput = (e) => {
    project.style[k] = k === 'active_color' ? e.target.value : +e.target.value
    changed()
  }
$('ratio').onchange = (e) => {
  project.aspect_ratio = e.target.value
  syncStyle()
  changed()
}
$('name').oninput = (e) => {
  project.name = e.target.value.trim() || 'Untitled'
  changed()
}
const panels = { captionsTab: 'captions', styleTab: 'tune', motionTab: 'animate', soundTab: 'sounds' }
function tab(selected = 'captionsTab') {
  for (const [button, panel] of Object.entries(panels)) {
    $(button).setAttribute('aria-pressed', button === selected)
    $(panel).hidden = button !== selected
  }
  if (selected === 'motionTab') animations.open()
  else animations.stop()
  if (selected === 'captionsTab') {
    for (const edit of $('blocks').querySelectorAll('.block button:nth-child(3)')) {
      edit.title = edit.ariaLabel = 'Timing and emphasis'
    }
  }
}
for (const id of Object.keys(panels)) $(id).onclick = () => tab(id)

// Preserve recorded boundaries for spelling fixes, redistribute only when length changes.
function setWords(block, text) {
  block.words = editWords(block, text)
  block.text = block.words.map((w) => w.text).join(' ')
}
const review = document.createElement('button')
review.id = 'checkCaption'
review.hidden = true
$('blocks').before(review)
function updateReview() {
  const rows = $('blocks').querySelectorAll('.check')
  review.hidden = !rows.length
  if (!rows.length) return
  review.textContent =
    'Check ' + rows.length + (rows.length === 1 ? ' unusual caption' : ' unusual captions') + ' →'
  review.onclick = () => {
    const editor = rows[0].querySelector('textarea')
    editor.focus()
    editor.scrollIntoView({ block: 'nearest' })
  }
}
function renderBlocks() {
  const blocks = project.caption_blocks
  const lang = project.settings.detected
  $('count').textContent =
    blocks.length + ' captions' + (lang ? (lang === 'hi' ? ' · Hinglish' : ' · English') : '')
  $('blocks').replaceChildren()
  if (!blocks.length)
    $('blocks').innerHTML = '<p>No speech found. Add captions or regenerate in a different language.</p>'
  blocks.forEach((b, index) => {
    const row = document.createElement('div')
    row.className = 'block'
    row.innerHTML = `<button class="stamp" title="Jump to caption">${clock(b.start)}</button><textarea rows="2" aria-label="Caption ${index + 1}"></textarea><button class="icon" aria-label="Edit timing" title="Edit timing">${icon('settings')}</button><button class="icon" aria-label="Delete caption" title="Delete caption">${icon('close')}</button>`
    const editor = row.querySelector('textarea')
    editor.value = b.text
    row.classList.toggle('check', needsReview(b.text))
    const jump = () => {
      video.currentTime = b.start + 0.001
      draw()
    }
    row.firstChild.onclick = jump
    let original = b.words
    editor.onfocus = () => {
      original = b.words
      video.pause()
      jump()
    }
    editor.oninput = () => {
      // Intermediate keystrokes can temporarily merge or remove words.
      b.words = original
      setWords(b, editor.value)
      row.classList.toggle('check', needsReview(editor.value))
      updateReview()
      changed()
    }
    {
      const edit = row.children[2]
      edit.title = edit.ariaLabel = 'Timing and emphasis'
    }
    row.children[2].onclick = () => timing(b, index)
    row.lastChild.onclick = () => {
      blocks.splice(index, 1)
      renderBlocks()
      changed()
    }
    $('blocks').append(row)
  })
  updateReview()
  draw()
}
function timing(b, index, create = false) {
  video.pause()
  const blocks = project.caption_blocks
  const min = blocks[index - 1]?.end || 0
  const max = blocks[create ? index : index + 1]?.start ?? project.duration
  dialog(
    create ? 'Add caption' : 'Timing and emphasis',
    '<label>Start (seconds)<input type="number" step=".001" id="start"></label><label>End (seconds)<input type="number" step=".001" id="end"></label><p></p><button class="primary">Apply</button>',
  )
  let accent
  if (!create && b.words.length) {
    const label = document.createElement('label')
    label.textContent = 'Emphasis'
    accent = document.createElement('select')
    label.append(accent)
    const auto = focusIndex(
      b.words.map(({ text }) => ({ text })),
      project.style,
    )
    accent.add(new Option('Auto · ' + b.words[auto].text, '-1'))
    b.words.forEach((word, i) => accent.add(new Option(word.text, String(i))))
    accent.value = String(b.words.findIndex((word) => word.is_highlight === true))
    $('content').prepend(label)
  }
  const wordFields = []
  if (!create && b.words.length > 1) {
    const details = document.createElement('details')
    details.className = 'wordTimes'
    details.innerHTML =
      '<summary>Word timing</summary><small>The first word follows the caption start. Adjust the others in seconds.</small>'
    for (const w of b.words.slice(1)) {
      const label = document.createElement('label')
      label.textContent = w.text
      const input = document.createElement('input')
      input.type = 'number'
      input.step = '0.01'
      input.value = Number(w.start.toFixed(3))
      label.append(input)
      details.append(label)
      wordFields.push(input)
    }
    $('content').querySelector('p').before(details)
    const scale = () => {
      const from = $('start').valueAsNumber,
        to = $('end').valueAsNumber
      if (!Number.isFinite(from) || !Number.isFinite(to) || from >= to) return
      wordFields.forEach((field, i) => {
        field.value = Number(
          (from + ((b.words[i + 1].start - b.start) * (to - from)) / (b.end - b.start)).toFixed(3),
        )
      })
    }
    $('start').onchange = $('end').onchange = scale
  }
  $('start').value = b.start
  $('end').value = b.end
  $('content').lastChild.onclick = () => {
    const start = $('start').valueAsNumber,
      end = $('end').valueAsNumber
    if (!(start >= min && end > start && end <= max)) {
      $('content').querySelector('p').textContent =
        'Choose a range between ' + min.toFixed(3) + ' and ' + max.toFixed(3) + ' seconds.'
      return
    }
    if (!create && b.words.length) {
      const timed = retimeWords(b.words, [start, ...wordFields.map((field) => field.valueAsNumber)], end)
      if (!timed) {
        $('content').querySelector('p').textContent =
          'Word times must increase and stay inside this caption.'
        return
      }
      b.words = timed
    }
    if (accent)
      b.words.forEach((w, i) => {
        if (i === Number(accent.value)) w.is_highlight = true
        else delete w.is_highlight
      })
    Object.assign(b, { start, end })
    if (create) {
      setWords(b, b.text)
      blocks.splice(index, 0, b)
    }
    modal.close()
    renderBlocks()
    changed()
    const field = $('blocks').children[index].querySelector('textarea')
    field.focus()
    if (create) field.select()
  }
}
$('add').onclick = () => {
  const blocks = project.caption_blocks
  let start = video.currentTime
  for (let i = 0; i <= blocks.length; i++) {
    const end = Math.min(blocks[i]?.start ?? project.duration, start + 2)
    if (end - start > 0.1)
      return timing({ id: uid(), words: [], text: 'New caption', start, end }, i, true)
    if (blocks[i]) start = Math.max(start, blocks[i].end)
  }
  warn('No gap left here. Move earlier or shorten a caption first.')
}
$('find').onclick = () => {
  dialog(
    'Find & replace',
    '<input aria-label="Find" placeholder="Find"><input aria-label="Replace with" placeholder="Replace with">' +
      '<label class="remember"><input type="checkbox" id="remember">Remember this spelling for future videos</label><p id="spellNotice" role="status"></p>' +
      '<button class="primary">Replace all</button>',
  )
  $('content').lastChild.onclick = () => {
    const [find, replace] = Array.from($('content').querySelectorAll('input'), (i) => i.value)
    if (!find) return
    if ($('remember').checked) {
      try {
        if (find.includes('=') || replace.includes('='))
          throw new Error('Remove the equals sign from the spelling.')
        const next = readSpellings(find + '=' + replace)
        const rules = readSpellings(localStorage.getItem(spellingKey) || '')
        for (const [key, value] of next) rules.set(key, value)
        const saved = Array.from(rules, ([k, v]) => k + ' = ' + v.join(' ')).join('\n')
        if (saved.length > 5000)
          throw new Error('Remove some saved spellings in Transcription settings first.')
        localStorage.setItem(spellingKey, saved)
        project.caption_blocks = correctBlocks(project.caption_blocks, next)
      } catch (e) {
        $('spellNotice').textContent = e.message
        return
      }
    } else {
      for (const b of project.caption_blocks)
        if (b.text.includes(find))
          setWords(
            b,
            b.text.replaceAll(find, () => replace),
          )
    }
    modal.close()
    renderBlocks()
    changed()
  }
}
$('group').onchange = (e) => {
  const n = +e.target.value
  const words = project.caption_blocks.flatMap((b) => b.words)
  const blocks = []
  for (const word of words) {
    let b = blocks.at(-1)
    if (!b || b.words.length === n || word.start - b.end >= 0.3 || /[.?!]$/.test(b.text)) {
      b = { id: uid(), start: word.start, words: [] }
      blocks.push(b)
    }
    b.words.push(word)
    b.end = word.end
    b.text = b.words.map((w) => w.text).join(' ')
  }
  project.settings.words_per_line = n
  project.caption_blocks = blocks
  renderBlocks()
  changed()
}
$('recap').onclick = () => {
  dialog(
    'Regenerate captions',
    '<label>Language<select id="lang">' +
      $('language').innerHTML +
      '</select></label>' +
      options() +
      '<p>Regenerating replaces the current caption edits.</p><button class="primary">Regenerate captions</button>',
  )
  $('model').value = project.settings.model_name.split('/').at(-1).replace('faster-whisper-', '')
  $('lang').value = project.settings.language || 'auto'
  $('content').lastChild.onclick = () => {
    const params = new URLSearchParams({
      model_name: $('model').value,
      language: $('lang').value,
      words_per_line: project.settings.words_per_line,
    })
    run('Regenerating captions', async (id) => {
      await flush()
      project = await request(api + '/' + project.id + '/retranscribe?' + params + '&job_id=' + id, {
        method: 'POST',
      })
      if (!device)
        project.caption_blocks = correctBlocks(
          project.caption_blocks,
          readSpellings(localStorage.getItem(spellingKey) || ''),
        )
      renderBlocks()
      changed()
      tab()
    })
  }
}
$('export').onclick = () => {
  video.pause()
  dialog(
    'Export',
    '<label>Format<select id="format">' +
      (project.audio_only
        ? ''
        : '<option value="mp4">MP4 · Captioned video</option>' +
          (device ? '<option value="webm">WebM · Captioned video</option>' : '')) +
      (device
        ? '<option value="wav">WAV · Mixed audio</option>'
        : '<option value="m4a">M4A · Mixed audio</option>') +
      '<option value="srt">SRT · Subtitles</option><option value="vtt">VTT · Web subtitles</option><option value="txt">TXT · Transcript</option>' +
      (device ? '' : '<option value="mov">MOV · Transparent</option>') +
      '</select></label><label id="size">Resolution<select id="resolution"><option value="0">1080p</option><option value="720">720p</option></select></label><label id="audioRow">Include audio<input id="includeAudio" class="switch" type="checkbox" role="switch" checked></label><button class="primary">Download</button>',
  )
  $('format').onchange = () => {
    $('audioRow').hidden = $('size').hidden = !['mp4', 'webm'].includes($('format').value)
  }
  if (device) $('resolution').value = '720'
  $('format').onchange()
  $('content').lastChild.onclick = () => {
    const fmt = $('format').value,
      include_audio = $('audioRow').hidden || $('includeAudio').checked,
      resolution = $('resolution').value
    run('Exporting ' + fmt.toUpperCase(), async (job_id) => {
      await flush()
      const response = await request(
        '/api/export',
        json({ project_id: project.id, fmt, resolution, include_audio, job_id }),
        true,
      )
      const link = document.createElement('a')
      link.href = URL.createObjectURL(await response.blob())
      link.download = project.name + '.' + fmt
      document.body.append(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(link.href), 60000)
    })
  }
}
async function route() {
  const id = location.hash.slice(1)
  if (busy && modal.open) {
    history.replaceState(null, '', '#' + (project?.id || ''))
    return
  }
  try {
    video.pause()
    if (project) await flush()
    const p =
      created && created.id === id
        ? created
        : id
          ? await request(api + '/' + encodeURIComponent(id))
          : null
    created = null
    if (location.hash.slice(1) !== id) return
    animations.stop()
    project = p
    $('nav').hidden = $('home').hidden = !!p
    $('editNav').hidden = $('editor').hidden = !p
    if (!p) {
      gallery()
      video.removeAttribute('src')
      video.load()
      return
    }
    $('name').value = p.name
    $('saved').textContent = 'Saved'
    $('seek').max = p.duration
    $('duration').textContent = clock(p.duration)
    video.src = p.media_url
    video.muted = false
    $('mute').innerHTML = icon('volume')
    video.onloadedmetadata = () => {
      const first = p.caption_blocks[0]
      video.currentTime = first ? Math.min(first.start + 0.05, first.end) : 0
      draw()
    }
    for (const b of p.caption_blocks) {
      b.words = (b.words || []).filter((w) => w.type !== 'spacing')
      if (b.words.map((w) => w.text).join(' ') !== b.text) setWords(b, b.text)
    }
    collections($('editorCollections'), $('presets'), p.style.template_id)
    await sounds.setup()
    syncStyle()
    renderBlocks()
    tab()
    window.scrollTo(0, 0)
  } catch (e) {
    warn(e)
    if (!dirty && id) location.hash = ''
    else if (project) history.replaceState(null, '', '#' + project.id)
  }
}
window.onhashchange = route
route()

if (location.search === '?sample=1' && !location.hash) {
  history.replaceState(null, '', location.pathname)
  create()
}
