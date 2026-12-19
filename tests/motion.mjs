import assert from 'node:assert/strict'
import { effects, setMotion, wordMotion, motionFrame } from '../static/js/motion.js'
import { presets, styleFor } from '../static/js/panels/templates.js'
for (const preset of presets) {
  const style = styleFor(preset)
  const before = structuredClone(style)
  assert.equal(wordMotion(style, style.font_family), null)
  setMotion(style, '', 'rise')
  assert.equal(wordMotion(style, style.font_family), 'rise')
  if (style.keyword_scale) {
    setMotion(style, style.keyword_font, 'off')
    assert.equal(wordMotion(style, style.keyword_font), 'off')
    assert.equal(wordMotion(style, style.font_family), 'rise')
    const copy = { ...style }
    setMotion(copy, style.keyword_font, 'preset')
    assert.equal(wordMotion(copy, style.keyword_font), null)
    assert.equal(wordMotion(style, style.keyword_font), 'off')
    setMotion(style, style.keyword_font, 'inherit')
    assert.equal(wordMotion(style, style.keyword_font), 'rise')
  }
  setMotion(style, '', 'preset')
  assert.deepEqual(style, before)
}
for (const id of Object.keys(effects)) {
  const word = { start: 1, end: 1.12 }
  assert.equal(motionFrame(id, word, 0.9999), null)
  for (const t of [1, 1.02, 1.05, 1.12, 2]) {
    const frame = motionFrame(id, word, t)
    assert.ok(Object.values(frame).every(Number.isFinite), id)
    assert.ok(frame.alpha > 0 && frame.alpha <= 1 && frame.sx > 0 && frame.sy > 0)
  }
  assert.equal(motionFrame(id, word, 1.12).t, 1)
}
console.log('Checked', Object.keys(effects).length, 'motions across', presets.length, 'presets')
