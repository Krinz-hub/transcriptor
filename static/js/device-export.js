import { blockIndex } from './timing.js'
import { paint } from './canvas.js'
import { loadPair } from './pairs.js'
import { loadEffects } from './sounds.js'

function stamp(time, sep) {
  const ms = Math.round(time * 1000)
  return (
    [Math.floor(ms / 3600000), Math.floor(ms / 60000) % 60, Math.floor(ms / 1000) % 60]
      .map((n) => String(n).padStart(2, '0'))
      .join(':') +
    sep +
    String(ms % 1000).padStart(3, '0')
  )
}
function subtitles(blocks, fmt) {
  if (fmt === 'txt') return blocks.map((b) => b.text).join('\n')
  const vtt = fmt === 'vtt',
    sep = vtt ? '.' : ','
  return (
    (vtt ? 'WEBVTT\n\n' : '') +
    blocks
      .map(
        (b, i) =>
          (vtt ? '' : i + 1 + '\n') +
          stamp(b.start, sep) +
          ' --> ' +
          stamp(b.end, sep) +
          '\n' +
          b.text +
          '\n',
      )
      .join('\n')
  )
}
async function mixer(track) {
  if (!track?.events?.length || track.enabled === false || !track.volume) return
  const context = new OfflineAudioContext(1, 1, 48000)
  const buffers = await loadEffects(context, track.events)
  const events = track.events.map((e) => ({ ...e, samples: buffers.get(e.id).getChannelData(0) }))
  return (audio, timestamp) => {
    for (const e of events) {
      const off = Math.round((e.time - timestamp) * audio.sampleRate)
      if (off >= audio.length || off + e.samples.length <= 0) continue
      for (let ch = 0; ch < audio.numberOfChannels; ch++) {
        const data = audio.getChannelData(ch)
        for (let i = Math.max(0, off); i < Math.min(data.length, off + e.samples.length); i++) {
          data[i] = Math.min(
            1,
            Math.max(-1, data[i] + e.samples[i - off] * track.volume * 0.01 * e.gain),
          )
        }
      }
    }
  }
}
async function wav(file, mix) {
  const context = new OfflineAudioContext(1, 1, 48000)
  const audio = await context.decodeAudioData(await file.arrayBuffer())
  mix?.(audio, 0)
  const channels = audio.numberOfChannels,
    size = 2 * channels * audio.length
  const data = new DataView(new ArrayBuffer(44 + size))
  const write = (pos, text) => [...text].forEach((c, i) => data.setUint8(pos + i, c.charCodeAt(0)))
  write(0, 'RIFF')
  data.setUint32(4, 36 + size, true)
  write(8, 'WAVEfmt ')
  data.setUint32(16, 16, true)
  data.setUint16(20, 1, true)
  data.setUint16(22, channels, true)
  data.setUint32(24, 48000, true)
  data.setUint32(28, 96000 * channels, true)
  data.setUint16(32, channels * 2, true)
  data.setUint16(34, 16, true)
  write(36, 'data')
  data.setUint32(40, size, true)
  for (let c = 0; c < channels; c++) {
    const plane = audio.getChannelData(c)
    for (let i = 0; i < plane.length; i++)
      data.setInt16(44 + 2 * (i * channels + c), Math.max(-1, Math.min(1, plane[i])) * 32767, true)
  }
  return new Blob([data], { type: 'audio/wav' })
}
export async function render(p, file, { fmt, resolution, include_audio = true }, progress) {
  if (['txt', 'vtt', 'srt'].includes(fmt))
    return new Blob([subtitles(p.caption_blocks, fmt)], { type: 'text/plain;charset=utf-8' })
  const mix = include_audio ? await mixer(p.sfx_track) : null
  if (fmt === 'wav') return wav(file, mix)
  if (!window.VideoEncoder)
    throw new Error('Video export needs WebCodecs. Try desktop Chrome over HTTPS or download subtitles.')
  const M = await import('/vendor/mediabunny.min.mjs')
  const input = new M.Input({ formats: M.ALL_FORMATS, source: new M.BlobSource(file) })
  const mp4 = fmt === 'mp4'
  const output = new M.Output({
    format: mp4 ? new M.Mp4OutputFormat() : new M.WebMOutputFormat(),
    target: new M.BufferTarget(),
  })
  const [w, h] = p.aspect_ratio.split(':').map(Number)
  const unit = (Number(resolution) || 1080) / Math.min(w, h)
  const canvas = document.createElement('canvas'),
    overlay = document.createElement('canvas')
  const width = (canvas.width = overlay.width = Math.round((unit * w) / 2) * 2)
  const height = (canvas.height = overlay.height = Math.round((unit * h) / 2) * 2)
  const ctx = canvas.getContext('2d', { alpha: false })
  const blocks = p.caption_blocks
  if (p.style.keyword_scale) await loadPair(p.style)
  await document.fonts.ready
  try {
    const conversion = await M.Conversion.init({
      input,
      output,
      tracks: 'primary',
      video: {
        codec: mp4 ? 'avc' : 'vp9',
        bitrate: 4500000,
        processedWidth: width,
        processedHeight: height,
        process(frame) {
          ctx.fillStyle = 'black'
          ctx.fillRect(0, 0, width, height)
          frame.drawWithFit(ctx, { fit: 'contain' })
          const t = frame.timestamp
          const b = blocks[blockIndex(blocks, t)]
          if (b) {
            paint(overlay, b, p.style, t)
            ctx.drawImage(overlay, 0, 0)
          }
          return canvas
        },
      },
      audio: !include_audio
        ? { discard: true }
        : {
            codec: mp4 ? 'aac' : 'opus',
            ...(mix
              ? {
                  sampleRate: 48000,
                  process(sample) {
                    const audio = sample.toAudioBuffer()
                    mix(audio, sample.timestamp)
                    return M.AudioSample.fromAudioBuffer(audio, sample.timestamp)
                  },
                }
              : {}),
          },
    })
    if (!conversion.isValid || conversion.utilizedTracks.length < (include_audio ? 2 : 1))
      throw new Error(
        'This browser cannot encode this recording as ' +
          fmt.toUpperCase() +
          '. Try ' +
          (mp4 ? 'WebM' : 'MP4') +
          ' or download SRT.',
      )
    conversion.onProgress = (frac) =>
      progress({
        percent: 100 * frac,
        detail: 'Rendering on this device · ' + Math.floor(frac * 100) + '%',
      })
    await conversion.execute()
    return new Blob([output.target.buffer], { type: 'video/' + fmt })
  } finally {
    input.dispose()
  }
}
