import assert from 'node:assert/strict'
import { cues } from '../static/js/sounds.js'
import { presets, styleFor } from '../static/js/panels/templates.js'
const blocks = Array.from({ length: 15 }, (_, i) => ({
  words: [
    { start: i, text: 'Make' },
    { start: i + 0.5, text: 'it', is_highlight: i === 4 },
  ],
}))
for (const preset of presets) {
  const style = styleFor(preset)
  const run = (id, trigger) => cues(blocks, style, { id, trigger })
  for (const id of ['flow', 'punchy', 'playful']) {
    const list = run(id, 'word')
    assert.deepEqual(list, run(id, 'word'))
    assert.ok(list.length < 15 && list.length > 4)
    assert.ok(list.every((e, i) => !i || (list[i - 1].id !== e.id && e.time > list[i - 1].time)))
    assert.equal(run(id, 'marked').length, 1)
  }
  assert.equal(run('ui_pop_01', 'word').length, 30)
  assert.equal(run('ui_tap_01', 'start').length, 15)
  assert.equal(run('trans_whoosh_01', 'focus')[4].time, 4.5 - 0.224)
}
console.log('Sound timing passed for', presets.length, 'presets')
