// Run against the static preview, with a temporary, empty Chrome profile.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const page = await browser.newPage({ reducedMotion: 'reduce' })
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.setDefaultTimeout(8000)
    await page.goto('http://127.0.0.1:8090/studio/?sample=1')
    const open = () => page.click('#motionTab')
    const choose = (id) => page.click('[data-effect="' + id + '"]')
    const values = () => page.locator('#motionTarget small').allTextContents()
    await open()
    const before = await page.locator('video').evaluate((v) => v.currentTime)
    await choose('rise')
    await page.click('[data-field=keyword_font]')
    await choose('pop')
    await page.waitForFunction(() => document.querySelector('#saved').textContent === 'Saved')
    assert.equal(await page.locator('video').evaluate((v) => v.currentTime), before)
    await page.reload()
    await open()
    assert.deepEqual(await values(), ['Rise', 'Rise', 'Pop'])
    // A style using a different accent must not inherit the previous face's override.
    for (const id of ['echo', 'studio']) {
      await page.click('#styleTab')
      await page.click('#presets [data-id="' + id + '"]')
      await open()
      assert.deepEqual(await values(), ['Rise', 'Rise', id === 'echo' ? 'Rise' : 'Pop'])
    }
    await page.click('[data-field=keyword_font]')
    await choose('inherit')
    assert.deepEqual(await values(), ['Rise', 'Rise', 'Rise'])
    await choose('off')
    await page.click('[data-field=font_family]')
    await choose('typewriter')
    assert.deepEqual(await values(), ['Rise', 'Typewriter', 'None'])
    await page.click('#motionReset')
    assert.deepEqual(await values(), ['Default', 'Default', 'Default'])
    for (const width of [320, 375, 760, 1280]) {
      await page.setViewportSize({ width, height: 810 })
      assert.ok(
        await page.evaluate(() =>
          ['.tabs', '#motionTarget', '#motionChoices'].every((s) => {
            const node = document.querySelector(s)
            return node.scrollWidth <= node.clientWidth + 1
          }),
        ),
        width + ' px',
      )
    }
    const result = await page.evaluate(async () => {
      const { paint } = await import('/js/canvas.js')
      const { presets, styleFor } = await import('/js/panels/templates.js')
      const { loadPair } = await import('/js/pairs.js')
      const { effects } = await import('/js/motion.js')
      const canvas = document.createElement('canvas')
      canvas.width = 180
      canvas.height = 320
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      const block = {
        start: 0.2,
        end: 1.15,
        words: [
          { text: 'Go', start: 0.2, end: 0.62 },
          { text: 'again', start: 0.62, end: 1.15, is_highlight: true },
        ],
      }
      const hasInk = () => ctx.getImageData(0, 0, 180, 320).data.some((v, i) => i % 4 === 3 && v > 0)
      let checked = 0
      for (const p of presets) {
        const style = styleFor(p)
        if (p.keyword) await loadPair(style)
        for (const id of Object.keys(effects)) {
          style.word_motion = id
          for (const t of [0.199, 0.27, 0.7, 1.08]) {
            paint(canvas, block, style, t)
            if (hasInk() !== t >= block.start) throw Error(p.id + ' ' + id + ' at ' + t)
          }
          checked++
        }
      }
      return checked
    })
    assert.equal(result, 600)
    assert.deepEqual(errors, [])
    console.log(
      'Verified',
      result,
      'style and motion combinations, saved overrides, reset and mobile controls',
    )
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
