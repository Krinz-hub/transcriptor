// This dedicated worker only reads same-origin assets. Termination releases WASM memory.
import { pipeline, env, Tensor } from '/vendor/transformers.min.js'
import modelSizes from './model-sizes.js'
import { energy, speechCuts, timedChunks, unstableChunks } from './timing.js'
env.allowLocalModels = true
env.allowRemoteModels = false
env.localModelPath = self.location.origin + '/models/'
env.backends.onnx.wasm.wasmPaths = self.location.origin + '/vendor/'
env.backends.onnx.wasm.numThreads = 1
// Transformers also emits download events for cache reads. Inspect only
// request keys so cached weights never get read into memory a second time.
async function modelProgress(name) {
  const pending = new Map(Object.entries(modelSizes[name]))
  if (env.useBrowserCache) {
    try {
      const cache = await caches.open('transformers-cache')
      const prefix = env.localModelPath + name + '/'
      for (const { url } of await cache.keys()) {
        if (url.startsWith(prefix)) pending.delete(url.slice(prefix.length))
      }
    } catch {
      // Storage can be disabled. The model can still load over the network.
    }
  }
  const total = [...pending.values()].reduce((sum, bytes) => sum + bytes, 0)
  const loaded = new Map()
  const preparing = { detail: 'Preparing speech recognition…', percent: 42 }
  postMessage({ ...preparing, percent: 3 })
  return ({ status, file, loaded: bytes }) => {
    if (!pending.has(file) || !['download', 'progress', 'done'].includes(status)) return
    if (status === 'done') bytes = pending.get(file)
    loaded.set(file, bytes ?? 0)
    const received = [...loaded.values()].reduce((sum, n) => sum + n, 0)
    if (received >= total) return postMessage(preparing)
    const mb = Math.ceil(total / 1e6)
    postMessage({
      detail: 'Downloading speech model · ' + mb + ' MB',
      percent: 3 + (39 * received) / total,
    })
  }
}

self.onmessage = async ({ data: { samples, language, model } }) => {
  try {
    const name = 'Xenova/whisper-' + model
    const asr = await pipeline('automatic-speech-recognition', name, {
      device: 'wasm',
      dtype: 'q8',
      progress_callback: await modelProgress(name),
    })
    postMessage({ detail: 'Listening on this device…', percent: 48 })
    let detected = language === 'hinglish' ? 'hi' : 'en'
    if (language === 'auto') {
      // Transformers.js 3 defaults to English. Score the two language tokens at the first decoder step.
      const { input_features } = await asr.processor(samples.subarray(0, 30 * 16000))
      const config = asr.model.generation_config
      const decoder_input_ids = new Tensor('int64', [BigInt(config.decoder_start_token_id)], [1, 1])
      const { logits } = await asr.model.forward({ input_features, decoder_input_ids })
      const score = (lang) => logits.data[config.lang_to_id['<|' + lang + '|>']]
      if (score('hi') > score('en')) detected = 'hi'
    }
    if (detected === 'hi' && model === 'tiny') {
      postMessage({ retry: samples }, [samples.buffer])
      return
    }
    postMessage({
      detail: 'Transcribing ' + (detected === 'hi' ? 'Hinglish' : 'English') + ' on this device…',
      percent: 55,
    })
    const cuts = detected === 'hi' && samples.length > 24 * 16000 ? speechCuts(energy(samples)) : [0]
    const chunks = []
    for (const [i, start] of cuts.entries()) {
      const input = samples.subarray(start, cuts[i + 1] ?? samples.length)
      if (!input.some((x) => Math.abs(x) > 0.0005)) continue
      if (i)
        postMessage({
          detail: 'Transcribing section ' + (i + 1) + ' of ' + cuts.length + '…',
          percent: 55 + (40 * start) / samples.length,
        })
      // Four subword tokens can be a single Hindi word. Allow short repeats
      // only for pause-bounded sections that fit in one decoder window.
      const relaxed = detected === 'hi' && cuts.length > 1 && input.length <= 24 * 16000
      const options = {
        task: 'transcribe',
        language: detected,
        no_repeat_ngram_size: relaxed ? 8 : 4,
        return_timestamps: 'word',
        chunk_length_s: 30,
        stride_length_s: 5,
      }
      let result = await asr(input, options)
      if (relaxed && unstableChunks(result.chunks, input.length / 16000)) {
        result = await asr(input, { ...options, no_repeat_ngram_size: 4 })
      }
      for (const c of timedChunks(result.chunks, input.length / 16000)) {
        const [from, to] = c.timestamp
        chunks.push({
          text: c.text,
          timestamp: [
            start / 16000 + from,
            to == null ? null : start / 16000 + Math.min(to, input.length / 16000),
          ],
        })
      }
    }
    postMessage({ chunks, detected })
  } catch (e) {
    postMessage({ error: e.message })
  }
}
