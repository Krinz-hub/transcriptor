# Capbox checks

## Browser-only build

The static site was served on loopback with no processing API. A browser fixture exercised the same code used for imports, IndexedDB project saves, recognition and exports. No POST, PUT or API requests were recorded by the static servers. The fixture loaded test clips from loopback. Real file selection supplies a browser File directly.

- Auto-detection selected English for [Wikipedia 20 – Jimmy](https://commons.wikimedia.org/wiki/File:Wikipedia_20_-_Jimmy.webm) and Hindi for a short [Devang Bhatt interview excerpt](https://commons.wikimedia.org/wiki/File:Arnab_Goswami_interview_by_Devang_Bhatt.webm). The latter opens with “Aaj Bharat mein kitne saare channels hain”. Tiny misheard “Wikipedia” as “the community”. Small produced the opening Hindi in Roman letters, then rendered “political interests” approximately as “poolitakal intars”. Both need editing. These samples cannot establish a general accuracy rate.
- Six seconds of English speech produced captions with PCM WAV, AAC M4A, MP3, FLAC, Ogg Opus and WebM Opus. A four-second silent WAV produced zero captions. The browser opened the stored projects again. Other browsers, devices and codecs may differ.
- An edited sample with Natural mix exported playable 720 × 1280 MP4 and WebM, mixed WAV and SRT. The 14-caption sample produced 8 spaced Natural accents. A single sound triggered on every word produced 44 cues. Mobile and desktop layouts were checked in the in-app browser.

## Python and Docker

```sh
.venv/bin/python -m pip install pytest httpx
.venv/bin/python -m pytest -q -rs tests
node --experimental-default-type=module tests/sounds.mjs
node --experimental-default-type=module tests/timing.mjs
node --experimental-default-type=module tests/spelling.mjs
.venv/bin/python scripts/check_audio.py english.webm hinglish.mp4
```

Use excerpts with speech in the first nine seconds. FFmpeg must support the listed fixture encoders. The script uses an isolated temporary directory and runs the actual recognizer. First use downloads model weights.

The suite passed 81 tests with one optional validator test skipped. The separate audio script passed 22 cases with Whisper Small. All 20 speech cases had valid word timing, previews and the expected language. Silence and pink noise produced no captions. Cases include 8 kHz mono and float WAV, stereo MP3, AAC and ALAC M4A, raw AAC, FLAC, Vorbis Ogg, Opus, AIFF, WMA, CAF, WebM and 3GP, plus quieter, faster, slower, delayed, noisy and echoing speech. AMR and every possible container/codec combination were not tested.

Each of 20 presets produced a short MP4 with the Python renderer. Sound timing tests cover each preset, all three mixes, individual effects and manual emphasis. The Docker smoke check used two separate sessions and exercised project isolation, blocked desktop operations and SRT, M4A and MP4 export. This was a loopback smoke test. Public load testing and a production security review remain outstanding.


## Timing and sound regression checks

The two reviewed excerpts have approximate start times marked by ear. The table compares mean absolute start error on matched words. It excludes words the model skipped or could not match. In the 1.45× run the reference is scaled by the speed factor, which is approximate. These are development checks on two voices, not accuracy guarantees.

| Path and clip | Matched starts | Before | After |
| --- | ---: | ---: | ---: |
| On-device Whisper Small, Hinglish | 43 | 80 ms | 50 ms |
| On-device Whisper Small, Hinglish at 1.45× | 29 | 72 ms | 48 ms |
| Python Whisper Small, English | 44 | 151 ms | 96 ms |
| Python Whisper Small, Hinglish | 44 | 308 ms | 75 ms |

The on-device comparison used the bundled model worker on mono 16 kHz audio. The faster clip still had missing and incorrect words, and one matched start was about 313 ms off. Manual review remains important. The older Python code redistributed time across entire segments. Both paths now use the recognizer's starts as anchors, move cues out of quiet gaps and separate coincident starts.

To repeat the browser rendering test, start the static preview at port 8090 as described in the README. With FFmpeg, Chrome and the optional development package playwright-core available, run `node tests/browser-sync.cjs`. It generates a two-second recording with a tone starting at 500 ms. The test checks the 25 presets at entrance, decodes the first captioned video frame and first audible sample, compares WAV effects on and off, and checks the track counts of silent MP4 and WebM files. The browser MP4 showed the first caption at frame 15 (500 ms at 30 fps), matching the tone. Python MP4 exports of Studio Glow and Echo also showed the cue at frame 15. This isolates rendering precision from recognition errors.


## Recurring spelling and fast speech checks

Run `node tests/browser-spellings.cjs` with playwright-core, Chrome and the static build served on port 8090. It substitutes known worker tokens to test correction, review, reuse and removal in a fresh browser. Use a separate real recording to evaluate recognition.

### Automatic captions on rapid Hinglish

We compared fresh automatic captions from one 36.6-second recording against a reviewed 164-word transcript. Word error rate is the number of word insertions, deletions and substitutions divided by the reference word count. The comparison ignores case and punctuation and counts Roman spelling differences. Saved corrections were disabled. The browser ran with automatic language selection in Chrome.

| Version | Previous errors | Updated errors | Previous WER | Updated WER |
| --- | ---: | ---: | ---: | ---: |
| Browser Small | 108 | 94 | 65.9% | 57.3% |
| Desktop Turbo | 64 | 48 | 39.0% | 29.3% |

The earliest browser build required 133 edits (81.1%). The browser now permits longer repeated sequences of subword tokens in short sections split at pauses. It retries a suspect section once with stricter repetition control. Turbo preserves short pauses inside sections while retaining speech detection. Both paths normalize common Roman spellings and join split forms such as “jis ke” when the words are close together. A change in spelling can lower WER without recovering missed speech.

On words matched to the same reference positions in both versions, mean absolute start error went from 42 to 47 ms in the browser (53 words) and 54 to 55 ms in Turbo (102 words). These approximate timings exclude missed words. Individual starts still differed by up to 430 ms in the browser and 270 ms in Turbo on the words matched in each updated transcript.

We used this clip to tune the settings. These are development results from one speaker. Review proper names, short words and rapid speech before publishing. The private recording, reviewed transcript and generated subtitles are excluded from the static build.

Run `node --experimental-default-type=module tests/spelling.mjs`, `node --experimental-default-type=module tests/timing.mjs` and `python -m pytest tests/test_sync.py` to check custom spelling precedence, short pauses, speech boundaries and timing. To benchmark new recordings, use a fresh browser profile, the same unedited audio and the same reviewed transcript for both builds. Compare the unedited output before applying any saved rules.


## Animation controls

Run `node --experimental-default-type=module tests/motion.mjs` and `python -m pytest tests/test_motion.py` for scope, timing and renderer checks. Serve the build on loopback port 8090 and run `node tests/browser-motion.cjs` with Chrome and playwright-core installed. The test checks all 25 styles with all 24 motion choices at four timestamps. It also checks font overrides after a reload and a style change, resetting, preserving the video position and fitting narrow panels. Use `node tests/browser-sync.cjs` to check the encoded cue against a reference tone.
