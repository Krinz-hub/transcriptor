const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { join } = require('node:path')
const { tmpdir } = require('node:os')
const { mkdtempSync, readFileSync, unlinkSync, rmdirSync } = require('node:fs')
function makePulse() {
  const tmp = mkdtempSync(join(tmpdir(), 'capbox-sync-'))
  const file = join(tmp, 'pulse.mp4')
  try {
    execFileSync('ffmpeg', [
      '-loglevel',
      'error',
      '-f',
      'lavfi',
      '-i',
      'color=black:s=360x640:r=30:d=2',
      '-f',
      'lavfi',
      '-i',
      'sine=frequency=460:sample_rate=48000:duration=0.7',
      '-af',
      'adelay=500,apad=whole_dur=2',
      '-c:v',
      'libx264',
      '-c:a',
      'aac',
      file,
    ])
    return readFileSync(file)
  } finally {
    try {
      unlinkSync(file)
    } catch (e) {
      if (e.code !== 'ENOENT') throw e
    }
    rmdirSync(tmp)
  }
}
const pulse = makePulse()
;(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const page = await browser.newPage()
    await page.route('**/sync.html', (r) =>
      r.fulfill({ path: join(__dirname, 'browser-sync.html'), contentType: 'text/html' }),
    )
    await page.route('**/pulse.mp4', (r) => r.fulfill({ body: pulse, contentType: 'video/mp4' }))
    page.on('pageerror', (e) => console.error(e.message))
    await page.goto('http://127.0.0.1:8090/sync.html')
    const result = page.locator('pre')
    await result
      .filter({ hasText: /Done|Error/ })
      .waitFor({ timeout: 30000 })
      .catch(() => {})
    const output = await result.textContent()
    console.log(output)
    for (const fmt of ['mp4', 'webm'])
      assert.ok(output.includes(fmt + ' silent export tracks: video 1 audio 0'))
    assert.ok(output.includes('25 presets appear on cue'))
    assert.ok(output.includes('First audible sample 0.500'))
    assert.match(output, /effects off 0\.00000 on 0\.[1-9]/)
    assert.ok(output.includes('First caption frame 15 at 0.500'))
  } finally {
    await browser.close()
  }
})().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
