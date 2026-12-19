# Capbox

Animated English and Roman Hinglish captions for short videos. [Vercel deployment and ad setup](docs/deployment.md#deploy-on-vercel) · [Styles and sound research](docs/caption-styles.md) · [Test notes](docs/testing.md)

## Run the on-device website

```sh
python3 scripts/build_static.py
python3 -m http.server 8090 --bind 127.0.0.1 --directory dist
```

Open [Capbox](http://127.0.0.1:8090/) in a current desktop browser. The script uses Python's standard library at build time. It downloads pinned model and browser assets and verifies their checksums. Serve only the generated `dist/` folder. Recordings, transcripts and renders stay on the visitor's computer. No Python application, GPU server or API key is required in production.

1. **Try a sample** opens an existing recording with reviewed captions. To run recognition on it, use Regenerate.
2. **Create captions** opens the studio. For a mixed clip, choose Hinglish if it starts in English. Browser mode accepts up to three minutes of decodable media. The default uses Whisper Tiny for English and Whisper Small for Hindi. Upgrade English to Small in Transcription settings.
3. **Captions** lets you seek by timestamp, correct text and use the gear to edit timing or choose an emphasis word. Open **Word timing** to fine-tune individual starts. New files and regenerated transcripts use speech-aware timing. Regenerate replaces your edits. Space plays or pauses outside form fields.
4. **Style** offers 25 word-timed looks. **Posters** contains six stacked font pairings. The browser uses supported installed fonts when available and shows the names of any substitutes under the selected pair. Try Studio Glow for bold text or Echo for cyan trails. Adjust grouping, position, frame and accent color.
5. **Animate** lets you choose one of 24 word effects across the video. Try **All words → Rise** and then **Accent font → Pop**. **Main font** and **Accent font** settings follow the named font throughout this project. Choose **Follow all** to remove one override, **Default** for the preset’s original motion or **None** for an instant reveal on each spoken word. Selecting a new effect under **All words** replaces the overrides. **Reset** restores the preset animation without changing your timing, text or sound.
6. **Sounds → Sound effects** starts off. Switch it off at any time to keep the original voice and remember your mix. Try Natural mix on emphasized words at 15–20%. Choose a mix to rotate effects with varied volume and pauses. Choose a single effect for precise per-word cues. Marked words follow manual emphasis.
7. **Export** creates MP4 or WebM where the browser can encode both tracks, mixed WAV audio, SRT, VTT or TXT. Video includes the active style and sound mix. Turn off **Export → Include audio** to remove the entire audio track. The player speaker icon only mutes preview. Subtitle files carry text and timing. My projects uses browser storage on this origin. Keep exported backups.

## Correcting recurring names

Use **Find & replace** and select **Remember this spelling for future videos**. Saved rules match whole words without regard to case. They can span caption lines and preserve the timing of surrounding words. Manage or delete rules in **Transcription settings → Saved spellings**. Each line uses the format `yutub = YouTube`. Rules stay in the current browser on the current site.

The browser can use a pair of words from the filename to restore matching sounds in Hinglish. Check names, fast speech and switches between languages before exporting. **Check unusual captions** jumps to potential problems such as mixed scripts or repeated fragments. This check cannot detect every wrong word.

## Optional Python editor

For more input codecs, a stronger Hinglish cleanup pipeline, M4A or transparent MOV, install Python 3.12, FFmpeg and ffprobe, then run `./setup.sh` and `./start.sh`. Open [the local editor](http://127.0.0.1:8000/). This version saves projects, exports and uploads under `data/`. Keep it on loopback. The model downloads on first use. The optional validator has separate dependencies in `requirements-validator.txt`. See the deployment guide for isolated Docker mode.
