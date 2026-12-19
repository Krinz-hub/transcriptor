// Serve dist/ on port 8090. Stub recognition only, so this exercises the
// actual editor, decoding, saved rules, project creation and review controls.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const { join } = require('node:path')
;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const page = await browser.newPage()
    page.setDefaultTimeout(10000)
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    await page.route('**/js/recognize.js', (r) =>
      r.fulfill({
        contentType: 'application/javascript',
        body: `
    self.onmessage=()=>postMessage({detected:"hi",chunks:[
      {text:"bhai",timestamp:[0,.38]},{text:"yutub",timestamp:[.38,.8]},{text:"video",timestamp:[.8,1.1]},
      {text:"bad\\ufffdword",timestamp:[1.1,1.5]}
    ]})`,
      }),
    )
    const open = async () => {
      await page.goto('http://127.0.0.1:8090/studio/')
      await page.waitForSelector('#gallery > button')
      await page.setInputFiles('#file', join(__dirname, '../static/media/sample.mp4'))
      await page.waitForSelector('.block textarea')
      await page.waitForFunction(() => document.querySelector('video').readyState >= 2)
    }
    await open()
    await page.click('#find')
    await page.fill('input[aria-label="Find"]', 'yutub')
    await page.fill('input[aria-label="Replace with"]', 'YouTube')
    await page.check('#remember')
    await page.click('#content button.primary')
    const first = page.locator('.block textarea').first()
    assert.equal(await first.inputValue(), 'bhai YouTube video')
    await page.click('#checkCaption')
    assert.equal(await page.evaluate(() => document.activeElement.value), 'bad\ufffdword')
    await page.keyboard.press('ControlOrMeta+a')
    await page.keyboard.type('edited')
    assert.ok(await page.locator('#checkCaption').isHidden())
    await page.waitForFunction(() => document.querySelector('#saved').textContent === 'Saved')
    await open()
    assert.equal(await first.inputValue(), 'bhai YouTube video')
    await page.goto('http://127.0.0.1:8090/studio/')
    await page.click('#settings')
    assert.equal(await page.inputValue('#spellings'), 'yutub = YouTube')
    await page.fill('#spellings', '')
    await page.click('#content button.primary')
    await open()
    assert.equal(await first.inputValue(), 'bhai yutub video')
    assert.deepEqual(errors, [])
    console.log('Remember, review, reuse on a new project and forget passed')
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
