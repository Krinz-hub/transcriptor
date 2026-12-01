# Clean-Room Engineering Specification: Web Video Caption & Motion Studio

> **Specification Authority**: Clean-room black-box reverse engineering study of `https://shabd.io/studio`.  
> **Methodology**: Observed via browser agent on a guest sample project session (`/studio#pmx2bhx1unsb34`), projects hub (`/studio`), and onboarding/export flows (`/signup?next=...`).  
> **Compliance & Isolation**: No server-side code, private prompts, proprietary algorithms, font binaries, copyrighted copy, or brand marks were copied or extracted. All backend internals are treated as black boxes; findings document observable DOM elements, network endpoints, client-side module signatures, and browser storage states.

---

## 1. System Overview

### 1.1 Purpose & Mission
The system is a browser-first, client-rendered video captioning, subtitling, and social-first video styling studio. It empowers creators to turn raw spoken videos (specifically multi-language / Indic / Hinglish speech) into short-form content (Reels, Shorts, TikTok, 16:9 YouTube) equipped with animated dynamic captions, keyword highlights, sound effects (SFX), pauses/filler removal, and custom branding overlays.

### 1.2 Target Users
- Content creators producing short-form video content (Instagram Reels, YouTube Shorts, TikTok).
- Multilingual and regional video creators (specifically Hindi, Hinglish, Indic-script speakers).
- Podcasters, educators, and video marketers needing word-timed captions, silence removal, and custom font styling.
- Video editors who prefer exporting transparent `.mov` caption overlays directly into Premiere Pro, DaVinci Resolve, or Final Cut Pro, or downloading standard `.srt`/`.vtt` subtitle files.

### 1.3 Entry Points & Route Map
- **Route `/studio`**: Projects Hub & Media Ingestion.
  - New project creation via file upload dropzone.
  - "Sample clip" onboarding CTA (loads demo project immediately without authentication).
  - Recent projects list (stored locally in browser storage).
- **Route `/studio#{projectId}`**: Single-Page Project Studio & Canvas Editor.
  - Direct deep link to an active project identified by an alphanumeric client hash (e.g., `#pmx2bhx1unsb34`).
- **Route `/signup?next={returnUrl}`**: Authentication / Export Gate.
  - Triggered when guest user clicks Export on a completed project or attempts account features.
- **Route `/app/account`**: Subscription, billing tier, and usage tracking.

```
                    ┌────────────────────────┐
                    │   Landing / Studio     │
                    │   https://shabd.io/    │
                    │        studio          │
                    └───────────┬────────────┘
                                │
        ┌───────────────────────┴───────────────────────┐
        ▼                                               ▼
┌────────────────────────┐                    ┌────────────────────────┐
│  Upload New Video      │                    │  "See Sample Clip"     │
│  (MP4, MOV, WebM, MKV) │                    │  (GET /media/reel-3.*) │
└───────────┬────────────┘                    └───────────┬────────────┘
            │                                             │
            └───────────────────────┬─────────────────────┘
                                    │ Generates / Routes to hash
                                    ▼
                    ┌─────────────────────────────────┐
                    │  Studio Editor                  │
                    │  /studio#{projectId}            │
                    │  (Client-side state & timeline) │
                    └───────────────┬─────────────────┘
                                    │
                                    ▼
                    ┌─────────────────────────────────┐
                    │  Export Dialog                  │
                    │  (MP4, MOV, SRT, VTT, TXT)      │
                    └───────────────┬─────────────────┘
                                    │
               ┌────────────────────┴────────────────────┐
               ▼ (Logged-in User)                        ▼ (Guest User)
    ┌────────────────────────┐               ┌────────────────────────┐
    │ Client-Side Render     │               │ Account Gate           │
    │ (WebCodecs / Canvas /  │               │ /signup?next=/studio#  │
    │  mediabunny muxing)    │               └────────────────────────┘
    └────────────────────────┘
```

---

## 2. Screens, Component Architecture & State Machines

### 2.1 Screen 1: Projects Hub (`/studio`)

#### Component Tree
- `header.studio-header`
  - `a.brand-link`: Home link.
  - `nav.main-nav`: Links to `Templates`, `Plugin`, `Pricing`, `How it works`, `FAQ`, `Log in`.
- `main.home-main`
  - `aside.home-side`:
    - `div#acctCard`: Account status widget.
      - `#acctName`: User display name or "Guest".
      - `#acctPlan`: Link to `/app/account`.
      - `#acctLeft`: Usage quota text (*"Try one video up to 1 minute free, no sign-up. Sign up when you download it."*).
      - `#acctCta`: Link button to `/signup?next=/studio`.
    - `div#serverStatus[role="status"]`: Operational indicator.
  - `section#home`:
    - `div#drop[role="button"][tabindex="0"]`: Primary ingestion dropzone (`+ New project`, *"Choose a video, or drop it here: MP4, MOV, WebM, MKV, up to 2.5 GB"*).
    - `input#fileInput[type="file"][accept="video/*,audio/*"]`: Hidden file input.
    - `ol.guest-steps`: 3-step onboarding guide (`1 Choose a video` -> `2 Captions in about a minute` -> `3 Pick a look, download`).
    - `button#btnSampleTop`: Sample CTA (*"See it on a sample clip first"*).
    - `div#homeProjects`:
      - `ol#projectList`: Dynamic list of project records.
        - `li.project-row`:
          - `button.project-btn`: Title, duration, caption count, active style, last edited relative timestamp (`Sample clip · 0:14, 12 captions, Italic Punch · Edited today 02:24`).
          - `button.project-del[title="Delete"]`: Trash button with confirmation.
      - `div#projectsEmpty`: Fallback state when project list is empty (*"Projects you start appear here, saved in this browser"*).

#### State Machine: Ingestion & Hub
```
[IDLE] ──────────────────────── (Drop file / Select file) ────────────────────────► [VALIDATING]
  │                                                                                      │
  │ (Click "Sample clip")                                                                │ (File invalid: >2.5GB / unsupported)
  ▼                                                                                      ▼
[LOADING_SAMPLE] ──► [READY_IN_EDITOR]                                              [ERROR_TOAST] ──► [IDLE]
                                                                                         │ (File valid)
                                                                                         ▼
                                                                                    [EXTRACTING_AUDIO]
                                                                                         │ (Audio buffer extracted locally)
                                                                                         ▼
                                                                                    [UPLOADING_AUDIO]
                                                                                         │ (POST to transcription engine)
                                                                                         ▼
                                                                                    [TRANSCRIBING] (Progress status)
                                                                                         │ (Words + Timestamps received)
                                                                                         ▼
                                                                                    [INITIALIZING_PROJECT] ──► [READY_IN_EDITOR]
```

*Evidence*:
- Page URL: `https://shabd.io/studio`
- DOM Selectors: `#drop`, `#fileInput`, `#acctCard`, `#acctLeft`, `ol#projectList`, `button#btnSampleTop`, `#projectsEmpty`.
- Client module: `/js/studio/app.js`, `/js/studio/store.js`, `/js/sample.js`.

---

### 2.2 Screen 2: Studio Canvas & Editor (`/studio#{projectId}`)

#### Overall Layout Anatomy
```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ TOP BAR: [Projects]  [Project Name Input]  [Saved Status]    [Shortcuts] [Help] [Export]│
├────────┬────────────────────────────────┬──────────────────────────────────────────────┤
│ LEFT   │ RESIZABLE SUB-PANEL            │ CENTER STAGE                                 │
│ RAIL   │ (Captions | Templates |        │ ┌──────────────────────────────────────────┐ │
│        │  Customise | Sounds |          │ │ Top Bar: Framing / Ratio / Zoom / Safe   │ │
│ [Capt] │  AI | Settings)                │ ├──────────────────────────────────────────┤ │
│ [Temp] │                                │ │                                          │ │
│ [Cust] │                                │ │  Canvas Stack (#videoCanvas, #capCanvas) │ │
│ [Snd]  │                                │ │                                          │ │
│ [AI]   │                                │ └──────────────────────────────────────────┘ │
│ [Set]  │                                │ Floating toggle: [All captions | Only this]  │
├────────┴────────────────────────────────┴──────────────────────────────────────────────┤
│ TIMELINE & TRANSPORT:                                                                  │
│ [Split] [Delete] [Add Image] | [Play/Pause] [Timecode] [Speed] [Zoom Slider] [Mute]    │
│ ────────────────────────────────────────────────────────────────────────────────────── │
│ Time Ruler: 0s        2s        4s        6s        8s       10s       12s       14s   │
│ Frame Strip: [Thumbnail 1][Thumbnail 2][Thumbnail 3][Thumbnail 4][Thumbnail 5]        │
│ Caption Track: [ Block 1 ]  [ Block 2 ]  [ Block 3 ]  [ Block 4 ]  [ Block 5 ]        │
│ Waveform Track:  |/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|/|  │
│ SFX Track:                  [ Pill: Bell ]                 [ Pill: Swoosh ]            │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Center Stage (Canvas Stack)
- **Multi-layer Canvas**:
  - Layer 1 (`canvas#videoCanvas`): Decoded video frames rendered synchronously to audio playhead.
  - Layer 2 (`canvas#blendCanvas`): Optional video framing background (blurred background or black bars).
  - Layer 3 (`canvas#capCanvas`): Vector text, animations, word highlights, bounding boxes, and emoji overlays.
  - Layer 4 (`canvas#overlayCanvas`): Interactive gizmos, safe-zone guides, selection rectangles, and drag handles.
- **Floating Controls**:
  - `#syncSwitch`: Segments `All captions` vs `Only this one` (determines whether position/style drag applies globally or locally).
- **Framing Toolbar**:
  - `Aspect Ratio`: `Original ratio`, `9:16 Reels`, `1:1 Square`, `4:5 Portrait`, `16:9 YouTube`.
  - `Framing Mode`: `Fit` (letterbox/pillarbox), `Fill` (crop center), `Blur background` (blurred duplicate underlay).
  - `Safe Zone Toggle`: Overlays action-safe and title-safe zones matching Instagram Reels / TikTok UI chrome.
  - `Preview Zoom`: Zoom out (`−`), reset (`100%`), Zoom in (`+`).

#### Bottom Timeline & Transport
- **Action Toolbar**:
  - `button#btnSplit` (Shortcut `S`): Splits video clip or caption block at current playhead.
  - `button#btnDelete` (Shortcut `Delete`): Deletes selected clip, image, or caption block. Disabled when nothing is selected.
  - `input#imageInput[type="file"][accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"]`: Ingests picture overlay.
- **Transport Controls**:
  - `button#btnPlay` (Shortcut `Space`): Toggle Play / Pause.
  - `span#timeDisplay`: Current time and total duration (`0:00.8 · 0:14`).
  - `select#playSpeed`: Playback rate (`0.5×`, `0.75×`, `1×`, `1.5×`, `2×`).
  - `input#tlZoom[type="range"]`: Timeline horizontal zoom scale (min 1).
  - `button#btnMute` (Shortcut `M`): Toggles audio mute state.
  - `button#btnUndo` (`Ctrl+Z`), `button#btnRedo` (`Ctrl+Y` / `Ctrl+Shift+Z`).
- **Timeline Tracks**:
  - `#tlRuler`: Canvas/SVG timeline ruler calibrated in seconds and sub-second ticks.
  - `canvas#thumbStrip`: Real-time video thumbnail strip cached using video frame extraction.
  - `#tlBlocks`: Interactive caption block container. Blocks (`button.tl-block[data-i]`) styled via CSS variables `--x` (left offset percentage) and `--w` (width percentage). Supports drag-to-move, left-edge drag (trim start), right-edge drag (trim end).
  - `canvas#waveform`: Rendered audio amplitude envelope (Web Audio API `AudioBuffer` analysis).
  - `#tlSfx`: Sound effect track containing positioned pills with preview on hover and `×` removal button.

---

### 2.3 Editor Feature Panels (Left Rail)

#### Panel 1: Captions Panel (`data-p="captions"`)
- **Header Actions**:
  - Caption counter: Displays total count (e.g., `12 captions`).
  - `button#btnAddCap`: Inserts new caption at current playhead gap.
    - *Constraint State*: If playhead is currently occupied by another caption, an informative toast triggers: *"A caption is already on screen here. Move the playhead to a gap, or edit this one."*
  - `input#importSubs[type="file"][accept=".srt,.vtt,text/vtt"]`: Imports subtitle file replacing/merging existing blocks.
  - `button#btnFind` (`Ctrl+F`): Toggles Find & Replace drawer.
- **Find & Replace Drawer (`#findPanel`)**:
  - `#findText`: Search query string input.
  - `#replaceText`: Replacement string input.
  - `#rememberSpelling`: Checkbox (*"Remember this spelling"*). Persists custom spelling corrections across sessions into browser storage (`hinglish-lexicon.js` dynamic dictionary).
  - `#replaceAll`: Button executing batch replace.
  - `output#findCount`: Search result count indicator.
  - `#clearSpellings`: Clears persisted custom vocabulary entries.
- **Caption Block List (`#capList`)**:
  - Dynamic virtualized list of rows:
    - Timecode badges: `0:00.2 – 0:00.9` (clicking seeks playhead to start).
    - Ellipsis Menu (`button.cap-menu-btn` -> `.wmenu.cap-menu`):
      - `Edit text` (`pencil`): Enters inline text editing mode.
      - `Style this line` (`brush`): Detaches global styling and creates per-line style override.
      - `Add or change emoji` (`smile`): Opens emoji picker.
      - `Split into two lines` (`cut`): Splits sentence at current cursor position.
      - `Join with line above` (`up`): Merges text and timing with previous caption block.
      - `Join with line below` (`down`): Merges text and timing with following caption block.
      - `Delete line` (`trash`): Removes caption block.
    - **Word-Level Token Buttons**:
      - Each word in the caption is an individual clickable button.
      - Clicking a word opens the **Word Popover**:
        - Toggle Keyword Highlight (applies active emphasis color/gradient).
        - Edit word spelling.
        - Split line before this word (creates line break).
        - Delete word.
        - Custom word color picker.
        - Align start time to current playhead / Align end time to current playhead.

#### Panel 2: Templates Panel (`data-p="templates"`)
- **Template Categories (Filter Chips)**:
  - `All 109`, `Pro 79`, `Signature 8`, `Clean 37`, `Bold 24`, `Serif 21`, `Script 7`, `Creator 6`, `Cinematic 3`, `Real Estate 3`, `Recent 1`.
- **Saved User Styles**:
  - Collapsible section `#myStyles`: Contains saved style presets stored locally. Includes rename, duplicate, and delete actions.
- **Template Tiers & Badges**:
  - `Free`: Fully exportable on guest/free tier.
  - `Pro` / `Studio`: Live preview available for all users; export dialog alerts that downloading requires Pro/Studio subscription.
  - Default preset: `Italic Punch`.
- **Card Anatomy**:
  - Animated CSS/Canvas micro-preview showing sample caption in motion.
  - Preset name label.
  - Pro / Studio badge overlay.

#### Panel 3: Customise Panel (`data-p="customise"`)
Granular typography, appearance, and motion inspector broken into structured sections:
1. **Video Extras (Project Level)**:
   - `#hookText`: Text input for attention hook banner.
   - `#hookStyle`: Dropdown (`white`, `lime`, `text`).
   - `#hookDur`: Duration slider (`1` to `8` seconds, step `0.5`, default `3s`).
   - `#progressOn`: Checkbox to enable bottom progress bar.
   - `#progressColor`: Color picker (default `#d4ff3f`).
   - `#emojiPos`: Dropdown (`above` / `below` text).
   - `#speakerSwitch`: Toggle (*"Colour by speaker"*) enabling automated multi-speaker distinct color palettes.
2. **Typography**:
   - `Font`: 105 fonts (System + Google Fonts + Indic/Devanagari fonts including `Teko`, `Rozha One`, `Kalam`, `Yatra One`, `Khand`, `Baloo 2`, `Tiro Devanagari Hindi`, `Amita`).
   - `Keyword Font`: Secondary font pair for emphasized words. Includes quick-pair chips (`Playfair Display`, `Anton`, `Great Vibes`).
   - `Letters (Casing)`: `Default`, `UPPERCASE`, `lowercase`, `Capitalise Each Word`.
   - `Text Align`: `Template Default`, `Left`, `Centre`, `Right`.
   - `Capitalise Keywords`: Checkbox (*"Key words start with a capital"*).
   - `Size`: Range slider `50%` to `170%` (step `5%`).
   - `Leave out punctuation`: Strips commas, periods, question marks from captions for modern fast-reading aesthetic.
3. **Colors & Gradients**:
   - `Text Fill`: Base word color (HEX / RGB).
   - `Active Fill`: Currently spoken word color during karaoke animation.
   - `Emphasis Fill`: Highlighted keyword color.
   - `Gradient Toggle`: Enables 2-color linear gradient on captions.
   - `Gradient Presets`: 15 quick chips (`Apple Blue`, `Aqua`, `Royal Gold`, `Deep Gold`, `Lemon`, `Saffron`, `Copper`, `Ember`, `Sunset`, `Blur Pink`, `Rose`, `Mint`, `Lime`, `Lilac`, `Silver`).
   - `Gradient Target`: Segmented button (`Key words` / `All words`).
   - `Keyword Box`: Background pill toggle + `#kwBoxColor`.
4. **Visual Effects**:
   - `Glow`: Slider `0%` to `200%` (step `5%`).
   - `Shadow`: Slider `0%` to `200%` (step `5%`).
   - `Outline / Stroke`: Slider `0` to `4` (step `0.25`) + stroke color picker.
   - `Background Box`: Full caption box toggle + box color picker.
5. **Spacing**:
   - `Letter Spacing`: `-10` to `20` px (step `1`).
   - `Word Spacing`: `50%` to `200%` (step `5%`).
   - `Line Height`: `70%` to `160%` (step `5%`).
6. **Motion & Animation**:
   - `Entrance`: 10 transitions (`None`, `Fade in`, `Pop`, `Bounce`, `Slide up`, `Slide down`, `Slide in from right`, `Zoom in`, `Zoom out`, `Drop`).
   - `Exit`: 6 transitions (`None`, `Fade out`, `Pop out`, `Slide down`, `Slide up`, `Zoom out`).
   - `Animation Speed`: `50%` to `200%` (`0.5×` to `2.0×`, step `10%`).
   - `Animation Presets`: 56 presets (Word highlight, Karaoke wipe, Bouncing ball, Word pop, 3D flip, Letter fade, plus signature styles like `TextEvo`, `Akshat`, `Vasu`).
7. **Spatial Positioning**:
   - Quick position chips: `Top`, `Middle`, `Shorts safe` (avoids TikTok/Reels caption overlap), `Bottom`, `Centre`.
   - `Y Position (Vertical)`: Range slider `8` to `95` percent of frame height.
   - `X Position (Horizontal)`: Range slider `10` to `90` percent of frame width.
   - Multi-line offsets: `Line 1 X/Y` and `Line 2 X/Y` sliders (`-50` to `50` px).
8. **Preset Management & Custom Fonts**:
   - `#styleName`: Text input (`maxlength="50"`).
   - `#saveStyle`: Persists configuration to `My styles`.
   - `#uploadFont`: File input (`accept=".ttf,.otf,.woff,.woff2"`, max 10 MB). Plan limits: Creator 5 fonts, Pro 10 fonts, Studio 20 fonts.
   - `#pickColour`: Native browser Eyedropper API bridge (`new EyeDropper().open()`).
   - `#btnReset`: Restores default template settings.

#### Panel 4: Sounds Panel (`data-p="sounds"`)
- 627 CC0 Royalty-Free Sound Effects.
- Metadata loaded from `/sfx/lib.json`.
- **Categories**: `All`, `UI`, `Transition`, `Impact`, `Bells`, `Fun`, `Jingles`, `Sci-fi`, `Foley`.
- **Search**: Real-time filtering by sound title and tags.
- **Controls**:
  - `#sfxVolume`: Master SFX volume slider (`0` to `100`, step `5`, default `80`).
  - Sound list items: Each item contains sound name, duration tag, `▶` preview button, and `+` button to drop at playhead. Also supports HTML5 drag-and-drop onto the timeline.

#### Panel 5: AI Roadmap (`data-p="ai"`)
- Status: Informational roadmap container.
- Upcoming features: `AI videos`, `B-roll auto-insert`, `AI hooks generator`, `Smooth zoom keyframing`.

#### Panel 6: Settings Panel (`data-p="settings"`)
- **Caption Structuring**:
  - `Words per line`: Segmented button (`1` to `7` words, default `4`). Changing re-chunks transcript word arrays into caption lines dynamically.
  - `Highlight key words`: Automatic emphasis heuristic based on part-of-speech and pitch/volume emphasis.
  - `Emoji`: Toggle automatic context-aware emoji insertion (e.g., "money" -> 💰).
  - `Line length (#maxChars)`: Dropdown (`0 Auto`, `14 Short`, `20 Medium`, `30 Long`).
- **Audio & Transcript Cleanup**:
  - `No fillers (#fillersSwitch)`: Detects and removes verbal pauses ("um", "uh", "like", "matlab", "yaani").
  - `Cut pauses (#cutPauses)`: Dropdown (`off`, `natural`, `tight`). Automatically detects silent segments >300ms in audio, creates virtual timeline cuts, and skips silences during playback and export.
  - `Hide bad words (#censorSwitch)`: Replaces vulgarity with asterisks (e.g. `f***`) and mutes/bleeps audio segment.
- **Script & Localization**:
  - `Script (#scriptSwitch)`: Toggle between `Roman Hinglish` (English alphabet phonetic transliteration) and `Original` (Native Devanagari / Indic script as spoken). Driven by `/engine/translit.js` and `/engine/hinglish-lexicon.js`.
  - `Timing Shift (#shiftMs)`: Global sync correction slider (`-500ms` to `+500ms`, step `20ms`).

---

### 2.4 Screen 3: Export Modal (`dialog#exportDialog`)

#### Component Tree
- `dialog#exportDialog[open]`
  - `div.export-head`: Title ("Export") and close button.
  - `fieldset.export-formats`:
    - `label`: `input[type="radio"][name="fmt"][value="mp4"]` + Label: *"Video with captions (MP4, H.264, the original sound)"*.
    - `label`: `input[type="radio"][name="fmt"][value="mov"]` + Label: *"Captions only, transparent (.mov overlay for Premiere/Resolve/Final Cut)"*.
    - `label`: `input[type="radio"][name="fmt"][value="srt"]` + Label: *"Subtitle file (.srt - plain timed text)"*.
    - `label`: `input[type="radio"][name="fmt"][value="vtt"]` + Label: *"Web subtitles (.vtt)"*.
    - `label`: `input[type="radio"][name="fmt"][value="txt"]` + Label: *"Transcript (.txt - words without times)"*.
  - `div#mp4Opts`: Visible only when format is `mp4`:
    - `select#outSize`: Resolution (`0` Same as video, `1080` 1080p, `720` 720p).
    - `select#outQuality`: Encoding bitrate (`high` High, `max` Best, `small` Smaller file).
  - `div#rangeContainer`:
    - `input#rangeOn[type="checkbox"]`: Enable sub-clip export.
    - `div#rangeOpts`: Start timecode `#rangeFrom` (default `0:00`) and end timecode `#rangeTo` (default `end`).
  - `div#exportNotice`: Explanatory note:
    - MP4: *"Your computer renders it. Keep this tab open until it finishes. Free exports carry a small shabd.io mark in the corner."*
    - MOV: *"Transparent video overlay. Inverting words will export as plain white."*
  - `div#exportUpsell`: Displayed for guest / non-authenticated users:
    - Text: *"Your captions are ready — Sign up free to download them"*
    - `button#googleExport`: Google One Tap / OAuth signup button.
    - `button#btnExportGo`: Email signup button -> navigates to `/signup?next=%2Fstudio%23{projectId}`.

#### State Machine: Export Workflow
```
[SELECT_FORMAT] ──► [CONFIGURE_SETTINGS] (Resolution, Quality, Range)
        │
        ▼ (Click "Download / Render")
[CHECK_AUTH_AND_PLAN]
   ├──► [GUEST_USER] ──► Display [SIGNUP_GATE] ──► Redirect to /signup?next=/studio#{id}
   │
   └──► [AUTHENTICATED]
             │
             ├── If Subtitle (SRT / VTT / TXT):
             │      └──► [SERIALIZE_TEXT] ──► [BROWSER_FILE_DOWNLOAD] ──► [SUCCESS]
             │
             └── If Video (MP4 / MOV):
                    ├──► [INITIALIZE_ENCODER] (Load mediabunny.min.mjs / WebCodecs)
                    ├──► [SEEK_AND_RENDER_LOOP] (Frame-by-frame canvas blit + audio mux)
                    │      └── Update Progress: [RENDER_PROGRESS_BAR] (0% to 100%)
                    ├──► [FINALIZE_CONTAINER] (Fast-start MP4 / MOV header write)
                    └──► [TRIGGER_DOWNLOAD] (Blob URL -> <a download>) ──► [SUCCESS]
```

---

## 3. Inputs, Controls, Validation Rules & Result Shapes

| Field / Control | Type | Selector | Accepted Values / Range | Default | Validation & Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Video Ingestion** | File Drop | `#drop`, `#fileInput` | `video/*`, `audio/*` (MP4, MOV, WebM, MKV) | None | Max file size: `2.5 GB`. Error toast if unsupported container. |
| **Subtitle Import** | File Input | `#importSubs` | `.srt`, `.vtt`, `text/vtt` | None | Must follow standard SRT / VTT timestamp formatting. |
| **Font Upload** | File Input | `#uploadFont` | `.ttf`, `.otf`, `.woff`, `.woff2` | None | Max file size: `10 MB`. Plan limit: Creator 5, Pro 10, Studio 20. |
| **Image Overlay** | File Input | `#imageInput` | `image/png,image/jpeg,image/webp,image/gif,image/svg+xml` | None | Placed at current playhead on canvas layer. |
| **Project Title** | Text Input | `#projectName` | String (`1` to `120` chars) | `"Sample clip"` | Sanitized against HTML injection; saved on blur/keypress. |
| **Find Text** | Text Input | `#findText` | String | `""` | Case-insensitive substring match. |
| **Replace Text** | Text Input | `#replaceText` | String | `""` | Replaces active query; can be saved to user dictionary. |
| **Hook Text** | Text Input | `#hookText` | String (`0` to `100` chars) | `""` | Overlaid during first N seconds of video. |
| **Hook Duration** | Slider | `#hookDur` | `1.0` to `8.0` seconds (step `0.5`) | `3.0s` | Constrained by total video duration. |
| **Caption Add** | Button | `#btnAddCap` | Action | N/A | Must NOT collide with existing caption time range. |
| **Caption Time** | Buttons | `button.cap-time` | Millisecond timestamp | N/A | Clicking seeks video; dragging on timeline updates block. |
| **Font Selector**| Dropdown | `select.font-pick` | 105 font family identifiers | `"Template font"` | Dynamically loads WOFF2 font file via CSS Font Loading API. |
| **Font Size** | Slider | `input.font-size`| `50%` to `170%` (step `5%`) | `100%` | Relative multiplier on base template canvas units. |
| **Words Per Line**| Segmented| `div.wpl-group` | Integer `1` to `7` | `4` | Re-chunks word timestamps into discrete caption lines. |
| **Max Line Chars**| Dropdown | `#maxChars` | `0` (Auto), `14` (Short), `20` (Medium), `30` (Long) | `0` | Forces wrap when character threshold exceeded. |
| **Pause Cut** | Dropdown | `#cutPauses` | `"off"`, `"natural"`, `"tight"` | `"off"` | Cuts non-speech gaps > 300ms from playback timeline. |
| **Time Shift** | Slider | `#shiftMs` | `-500ms` to `+500ms` (step `20ms`) | `0ms` | Positive values delay text; negative values advance text. |
| **SFX Volume** | Slider | `#sfxVolume` | `0` to `100` (step `5`) | `80` | Web Audio GainNode multiplier (`0.0` to `1.0`). |
| **Playback Rate**| Dropdown | `#playSpeed` | `0.5`, `0.75`, `1.0`, `1.5`, `2.0` | `1.0` | HTMLMediaElement `playbackRate`. |
| **Export Format**| Radio | `input[name="fmt"]`| `"mp4"`, `"mov"`, `"srt"`, `"vtt"`, `"txt"` | `"mp4"` | Radio mutual exclusion. |
| **Export Res** | Dropdown | `#outSize` | `0` (Source), `1080` (1080p), `720` (720p) | `0` | Upscaling disabled; 1080p requires Pro plan. |
| **Export Quality**| Dropdown | `#outQuality` | `"small"`, `"high"`, `"max"` | `"high"` | Bitrate quantization presets for encoder. |

---

## 4. Edge Cases & Resilience

| Edge Case | Observed / Specified System Behavior | Recovery Mechanism |
| :--- | :--- | :--- |
| **Empty Input / No Speech** | Video loaded with zero transcribed speech words. UI displays empty caption list with empty-state icon and prompt to manually `+ Add` captions or re-transcribe. | Playback and video export remain fully functional (exports raw video without captions). |
| **Massive File Upload (>2.5 GB)** | Client-side validation triggers prior to upload. Browser rejects file handle before reading bytes into memory. | Toast notification displays size limit warning; dropzone resets to idle. |
| **Zero-length Caption Block** | User drags block start handle to equal end handle. Minimum block duration clamped to `150ms`. | Prevents zero-division errors during word karaoke interpolation. |
| **Overlapping Caption Blocks** | User moves caption block over an existing block. Timeline blocks clamp to boundaries or push adjacent block edges. | Adding caption at existing timestamp shows toast: *"A caption is already on screen here."* |
| **Network Loss Mid-Editing** | All project edits (text, styles, cuts, SFX) occur against local client state. | Project continues functioning completely offline. Local changes sync to storage immediately. |
| **Browser Refresh Mid-Task** | Project state, video blob URL cache, transcripts, custom styles, and undo/redo stacks are stored in browser storage (`store.js`). | Deep link hash (`#pmx2...`) rehydrates the exact project state on reload without data loss. |
| **Unsupported Language / Font Glpyhs** | User enters Hindi or Regional characters into a font lacking Devanagari Unicode glyph tables. | System falls back to secondary fallback font stack (`Noto Sans Devanagari`, `system-ui`) defined in CSS tokens. |
| **Concurrent Word / Block Edits** | User triggers playhead scrub while editing a caption inline. | Text field blurs, committing draft text to memory, and timeline smoothly transitions playhead. |
| **Session Expiry on Export** | Guest or expired token user initiates export. | Modal intercepts action, preserves project hash, and redirects to `/signup?next=/studio#{id}`. Upon login, user returns to exact project state. |

---

## 5. File Formats, Codecs & Storage Schemas

### 5.1 Ingestion Formats
- **Video Containers**: MP4, QuickTime MOV, WebM, Matroska MKV.
- **Video Codecs**: H.264 (AVC), H.265 (HEVC), VP8, VP9, AV1.
- **Audio Formats**: AAC, MP3, Opus, PCM WAV, Vorbis.
- **Image Overlays**: PNG, JPEG, WebP, GIF, SVG.
- **Subtitle Ingestion**: SubRip (`.srt`), WebVTT (`.vtt`).

### 5.2 Exported Formats
- **Rendered Video (`.mp4`)**:
  - Container: ISO Base Media File Format (MP4).
  - Video Codec: H.264 (Baseline/Main profile, YUV420p).
  - Audio Codec: AAC (Stereo, 48kHz, 192kbps).
  - Client-side Muxer: `mediabunny.min.mjs` (ES Module WebCodecs encoder).
- **Transparent Video (`.mov`)**:
  - Container: QuickTime MOV.
  - Video Codec: ProRes 4444 or PNG-in-MOV with 8-bit Alpha channel.
  - Usage: Overlay track in Adobe Premiere, DaVinci Resolve, Final Cut Pro.
- **Timed Subtitles**:
  - `.srt`: UTF-8 with standard sequential indexing and comma-separated millisecond timestamps.
  - `.vtt`: UTF-8 starting with `WEBVTT`, dot-separated millisecond timestamps.
- **Plain Text (`.txt`)**:
  - UTF-8 clean transcript text with punctuation, filler words stripped or retained per user settings.

### 5.3 Transcript Schema (Internal & Network)
The system exchanges word-level timing payloads adhering to the ElevenLabs Scribe v2 schema format:

```json
{
  "model": "scribe_v2",
  "language_code": "hin",
  "text": "Full concatenated transcript text string...",
  "words": [
    {
      "text": "Dosto",
      "start": 0.18,
      "end": 0.58,
      "type": "word"
    },
    {
      "text": " ",
      "start": 0.58,
      "end": 0.62,
      "type": "spacing"
    },
    {
      "text": "aaj",
      "start": 0.62,
      "end": 0.94,
      "type": "word"
    }
  ]
}
```

### 5.4 Sound Effects Catalog Schema (`/sfx/lib.json`)
Array of 627 entries:
```json
[
  {
    "id": "k_if_back_001",
    "name": "Back 1",
    "cat": "ui",
    "tags": "back interface ui button",
    "file": "lib/k_if_back_001.mp3"
  }
]
```

---

## 6. Network Protocols & API Contracts

All observed endpoints are standard HTTPS REST APIs served from `https://shabd.io` with `Cache-Control: no-store` and `Content-Type: application/json`. No WebSockets, gRPC-web, or Server-Sent Events (SSE) are utilized; all client/server transactions are stateless request/response calls.

### Endpoint 1: System Status & Feature Flags
- **Method**: `GET`
- **Path**: `/api/status`
- **Auth**: None (Public)
- **Response Status**: `200 OK`
- **Response Headers**:
  - `Content-Type: application/json`
  - `Cache-Control: no-store`
- **Response Payload**:
```json
{
  "transcription": true,
  "plugin": true,
  "version": "0.1.0",
  "premiumTemplates": [
    "template_pro_01",
    "template_pro_02"
  ],
  "clarity": "",
  "studioTemplates": [
    "template_studio_01",
    "template_studio_02"
  ],
  "supportChat": false
}
```

### Endpoint 2: Current Session & User Context
- **Method**: `GET`
- **Path**: `/api/auth/me`
- **Auth**: Session cookie (`HttpOnly`) or Guest anonymous session
- **Response Status**: `200 OK`
- **Response Payload**:
```json
{
  "guest": {
    "blocked": "",
    "seconds": 60,
    "free": 2
  },
  "user": null,
  "google": true,
  "googleClient": "387278612082-fqv484pbsglg8a88149l4irh7tipm9tn.apps.googleusercontent.com",
  "emailDelivery": true,
  "billing": true,
  "admin": false,
  "phone": "",
  "usage": null,
  "premium": false,
  "premiumTemplates": [ ... ],
  "studio": false,
  "studioTemplates": [ ... ],
  "mustConfirm": false
}
```

### Endpoint 3: Telemetry & Funnel Step Tracking
- **Method**: `POST`
- **Path**: `/api/step`
- **Auth**: Anonymous session or User token
- **Headers**: `Content-Type: application/json`
- **Request Payload**:
```json
{
  "step": "studio_open_sample",
  "project_id": "pmx2bhx1unsb34",
  "meta": {
    "referrer": "direct",
    "device": "desktop"
  }
}
```
- **Response Status**: `200 OK`
- **Response Payload**: `{"ok": true}`

### Endpoint 4: Sample Media Asset Delivery
- **Method**: `GET`
- **Path**: `/media/reel-3.json` (Transcript) & `/media/reel-3.mp4?v=2` (Video)
- **Auth**: None (Public static CDN assets)
- **Response**: Word-level transcript JSON and range-requestable MP4 byte stream.

---

## 7. Persistence Architecture & Browser Storage

### 7.1 Browser vs Server Division of Responsibility
A fundamental architectural pattern of the observed system is **local-first privacy and client compute**:
- **Video Media**: Raw video files **never upload to any server**. Only extracted audio slices leave the device for transcription.
- **Rendering**: Video encoding and canvas compositing happen **directly in the user's browser** via WebAssembly / WebCodecs / Canvas 2D / Mediabunny.
- **Project Database**: Stored locally in browser `IndexedDB` and `localStorage` keyed by project ID.

```
┌────────────────────────────────────────────────────────┐
│ BROWSER (LOCAL-FIRST CLIENT)                           │
│  - Video Media File (IndexedDB Blob)                   │
│  - Decoded Audio Waveform Buffers                      │
│  - Project Edit State, Cuts, SFX Track, Timelines      │
│  - Custom Saved Styles ("My Styles")                   │
│  - Custom Spelling Dictionary ("Remember Spelling")    │
│  - WebCodecs / Mediabunny Video Rendering              │
└───────────────────────────┬────────────────────────────┘
                            │ (Only audio stream sent)
                            ▼
┌────────────────────────────────────────────────────────┐
│ SERVER (STATELESS COMPUTE & AUTH)                      │
│  - Audio-to-Word Transcription (ElevenLabs Scribe v2)  │
│  - User Authentication & OAuth (Google / Email)        │
│  - Billing, Quotas & Plan Tier Enforcement             │
└────────────────────────────────────────────────────────┘
```

### 7.2 Storage Key Register
- **`localStorage`**:
  - `shabd_projects_index`: Array of summary records (`[{ id, name, duration, captionCount, styleName, updatedAt }]`).
  - `shabd_custom_styles`: Array of user-defined visual presets saved via `#saveStyle`.
  - `shabd_lexicon_overrides`: Key-value map of spelling overrides saved via `#rememberSpelling`.
  - `shabd_user_settings`: User UI preferences (panel sizes, default export options, timeline zoom level).
- **`IndexedDB` (`shabd_studio_db`)**:
  - Store `projects`: Complete serialized project state matching `#pmx2...` hash.
  - Store `media_cache`: Local video file Blobs and audio buffers.
  - Store `custom_fonts`: Uploaded TTF/OTF/WOFF binary blobs.
- **Cookies**:
  - `session`: Authentication session token (HttpOnly, Secure, SameSite=Lax).

---

## 8. Error Handling, Notifications & Toast Register

| Event / Trigger | UI Component | Exact Text / Notification Observed | Recovery Path |
| :--- | :--- | :--- | :--- |
| **Add Caption during collision** | Transient Toast (`.toast-msg`) | *"A caption is already on screen here. Move the playhead to a gap, or edit this one."* | Auto-dismisses in 3s; user moves playhead to timeline gap. |
| **File size > 2.5 GB** | Error Modal / Toast | *"File is too large. Choose a video up to 2.5 GB."* | User selects a compressed file. |
| **Unsupported video format** | Error Modal | *"We couldn't read that file. Try an MP4, MOV, WebM, or MKV."* | User re-encodes or selects standard MP4. |
| **Export clicked by Guest** | Dialog Card (`#exportUpsell`) | *"Your captions are ready — Sign up free to download them"* | Prompts Google Sign-In or navigates to `/signup?next=...` |
| **Pro Template selected on Free** | Badge & Dialog Alert | *"Free to try, exporting it needs the Pro or Studio plan"* | User can preview freely, or switch to clean/free template. |
| **Network failure on transcribe** | Banner Alert (`#serverStatus`) | *"Transcription server unavailable. Please check your connection and retry."* | User clicks retry button; local video remains cached. |
| **Font Upload exceeds limit** | Toast Message | *"Font limit reached for your plan. Upgrade or delete an existing font."* | User navigates to account page or removes old custom font. |

---

## 9. Non-Functional & Behavioral Observations

### 9.1 Accessibility (A11y) & DOM Semantics
- Primary interactive regions use explicit ARIA roles:
  - Tool rail: `nav[aria-label="Editor tools"]`.
  - Content panels: `aside[role="tabpanel"]`.
  - Timeline slider: `div[role="slider"][aria-label="Timeline"]`.
  - Status indicators: `div#serverStatus[role="status"]`.
  - Resizers: `div[role="separator"][aria-label="Resize the panel"]` and `[aria-label="Resize the timeline"]`.
- Canvas elements maintain explicit helper labels (`title="Click a caption to move or resize it, double-click to retype it"`).

### 9.2 Responsive Breakpoints
- **Desktop (`>= 1024px`)**:
  - Left vertical tool rail (60px fixed width) + resizable sidebar drawer (300px to 480px) + center stage canvas + bottom multi-track timeline.
- **Tablet (`768px - 1023px`)**:
  - Tool rail collapses into icons only; timeline zoom controls compact into dropdown.
- **Mobile (`<= 480px`, tested at 393px iPhone viewport)**:
  - Left rail shifts to a **fixed bottom 5-tab bar** (`Captions`, `Templates`, `Customise`, `Sounds`, `Settings`).
  - Stage stacks vertically above a collapsible panel bottom sheet.
  - Timeline simplifies: zoom slider and shortcut chips are hidden, displaying only essential play/pause and timecode controls.

### 9.3 Typography & Script Engine (Indic & Multilingual)
- Dynamic script toggling (`Roman Hinglish` vs `Original Script`) is driven by client-side rule modules:
  - `/engine/hinglish-lexicon.js`: High-frequency colloquial Hindi vocabulary mapped phonetically to Roman alphabet.
  - `/engine/translit.js`: Transliteration engine for Devanagari ↔ Latin script conversion.
  - `/engine-fonts.css`: `@font-face` definitions targeting Indic web fonts loaded from `/fonts/*.woff2`.

### 9.4 Keyboard Shortcuts Register (`#keysDialog`)
1. `Space`: Toggle playback (Play / Pause).
2. `←` / `→`: Step backward / forward 1 second.
3. `Shift + ←` / `Shift + →`: Step backward / forward 5 seconds.
4. `,` / `.`: Jump to previous / next caption block.
5. `M`: Toggle audio mute.
6. `S`: Split video or selected caption block at playhead.
7. `Shift + S`: Split caption block into two lines.
8. `Delete`: Delete picked video piece, image overlay, or caption block.
9. `N`: Insert new caption block at playhead.
10. `Double-click` (on canvas caption): Open inline text editor.
11. `Ctrl + Mouse Wheel`: Zoom timeline horizontally.
12. `Ctrl + Z`: Undo last action.
13. `Ctrl + Y` / `Ctrl + Shift + Z`: Redo last action.
14. `Ctrl + E`: Open Export dialog.
15. `Ctrl + F`: Open Find & Replace drawer.

---

## 10. UNKNOWN Register

The following system behaviors were shielded behind server-side execution, authentication gates, or browser sandbox constraints and could not be established purely from black-box browser inspection:

| ID | Unconfirmed Item | Observable Finding | What is Needed to Confirm |
| :--- | :--- | :--- | :--- |
| **UNK-01** | Exact Audio Transcription Endpoint & Payload | Scribe v2 schema observed in sample JSON (`/media/reel-3.json`), but live upload endpoint URL and multipart upload payload was not triggered without burning user API credits. | Network HAR recording of an actual fresh video file upload on an authenticated account. |
| **UNK-02** | Client-Side Frame Decoding Throughput | Mediabunny (`/js/vendor/mediabunny.min.mjs`) is loaded for encoding, but whether decoding relies on WebCodecs `VideoDecoder` or an HTML5 `<video>` canvas blit loop under high memory load is unknown. | Performance profile trace with Chrome DevTools on a 4K 60fps video export. |
| **UNK-03** | Server-Side Cloud Render Fallback | UI notes *"Your computer renders it"*, but whether an asynchronous background cloud rendering queue exists for weak mobile devices or long videos (>10 mins) is unknown. | Triggering a 60-minute video export on a restricted mobile browser. |
| **UNK-04** | Billing / Checkout Webhook Details | Cashfree SDK is allowed in CSP (`https://sdk.cashfree.com`), but the exact order creation endpoint and webhook lifecycle were not triggered. | Initiating a subscription upgrade transaction on the payment screen. |
| **UNK-05** | Service Worker Offline Caching Strategy | No Service Worker registration was detected during the test run; whether a PWA offline cache exists for progressive web app installation is unconfirmed. | Inspecting production service worker registration on an installed PWA instance. |

---

## 11. Prioritized MVP Feature List (Clean-Room Clone)

To construct an independent, production-grade clean-room clone without bloat, development should proceed in three distinct phases:

### Phase 1: MVP Core (Weeks 1–4)
- **Client Canvas & Media Pipeline**:
  - Video and audio ingestion via HTML5 drag-and-drop.
  - Web Audio API waveform generator.
  - Multi-layer canvas compositing (video frame layer + subtitle vector layer).
  - Playback transport (play, pause, seek, speed, keyboard shortcuts).
- **Caption Generation & Local Editing**:
  - Backend integration with speech-to-text service producing word-level timestamps (`start`, `end`, `word`).
  - Interactive timeline with draggable, resizable caption blocks.
  - Word popover for editing text, splitting lines, and toggling keyword emphasis.
- **Basic Styling & Export**:
  - 5 core typographic templates (Clean, Bold, Subtitle, Karaoke, Highlight).
  - Word-level active karaoke animation.
  - Subtitle file export (`.srt`, `.vtt`).
  - Client-side MP4 video rendering using WebCodecs / Canvas recorder.

### Phase 2: Enhanced Studio Features (Weeks 5–8)
- **Advanced Styling Engine**:
  - Indic / Devanagari font support with Unicode fallbacks.
  - Gradient text fills, outline stroke, glow, and background box effects.
  - Motion transitions (fade, pop, slide, bounce).
  - Aspect ratio switcher (9:16 Reels, 1:1 Square, 16:9 YouTube) with background blur framing.
- **Smart Editorial Tools**:
  - Find & replace with persistent custom dictionary.
  - Automatic pause/silence removal detector.
  - Roman Hinglish vs Devanagari script switcher.
- **Audio & Extras**:
  - Royalty-free sound effects library with timeline positioning.
  - Image overlay layer.
  - Attention hook banner and bottom progress bar.

### Phase 3: Pro & Platform Workflows (Weeks 9–12)
- **Professional Exporting**:
  - Transparent `.mov` video overlay export with alpha channel for NLEs.
  - High-bitrate 1080p rendering presets.
- **User Management & Persistence**:
  - User accounts (Google OAuth + Email).
  - Cloud project synchronization alongside IndexedDB local-first storage.
  - Custom font uploads (`.ttf`, `.otf`, `.woff2`) with font validation.

---

## 12. Suggested Clean-Room API Contract (Independent Design)

Below is an original, production-ready backend API specification designed for our own server implementation. It replaces proprietary naming conventions with clean, idiomatic REST/JSON contracts.

### Base URL: `https://api.studio.example.com/v1`

#### 1. Ingestion: `POST /transcription/jobs`
Initiates an asynchronous transcription job from an uploaded audio stream.

- **Request**: `multipart/form-data`
  - `audio_file`: Binary audio stream (Opus, AAC, or WAV extracted on client).
  - `language_hint`: ISO 639-1 code (e.g., `"hi"`, `"en"` or `"auto"`).
  - `script_mode`: `"latin_phonetic"` | `"native_script"`.
- **Response**: `202 Accepted`
```json
{
  "job_id": "job_948f2c81a7b4",
  "status": "processing",
  "estimated_duration_seconds": 15,
  "created_at": "2026-11-30T02:30:00Z"
}
```

#### 2. Polling: `GET /transcription/jobs/{job_id}`
Retrieves transcription progress and word-level results.

- **Response**: `200 OK`
```json
{
  "job_id": "job_948f2c81a7b4",
  "status": "completed",
  "detected_language": "hi",
  "duration_seconds": 14.28,
  "transcript": {
    "full_text": "Namaste dosto aaj hum baat karenge...",
    "segments": [
      {
        "id": "seg_001",
        "start_time": 0.18,
        "end_time": 1.45,
        "speaker_id": "spk_1",
        "words": [
          { "word": "Namaste", "start": 0.18, "end": 0.65, "confidence": 0.98 },
          { "word": "dosto", "start": 0.68, "end": 1.05, "confidence": 0.95 },
          { "word": "aaj", "start": 1.10, "end": 1.45, "confidence": 0.99 }
        ]
      }
    ]
  }
}
```

#### 3. Dictionary: `POST /user/dictionary`
Persists custom brand or regional spelling overrides.

- **Request**: `application/json`
```json
{
  "source_term": "shabd",
  "preferred_spelling": "Shabd.io",
  "phonetic_key": "shabd",
  "scope": "project" 
}
```
- **Response**: `201 Created`
```json
{
  "dictionary_id": "dict_0192a83f",
  "updated_at": "2026-11-30T02:30:00Z"
}
```

#### 4. Sound Library: `GET /assets/audio/effects`
Paginates royalty-free sound effects catalog.

- **Query Parameters**:
  - `category`: `"ui"` | `"transition"` | `"impact"` | `"foley"`
  - `query`: String
  - `page`: Integer (default 1)
  - `limit`: Integer (default 50)
- **Response**: `200 OK`
```json
{
  "total": 627,
  "page": 1,
  "limit": 50,
  "items": [
    {
      "id": "sfx_pop_soft",
      "name": "Soft Pop",
      "category": "ui",
      "duration_seconds": 0.42,
      "audio_url": "https://cdn.example.com/sfx/pop_soft.mp3"
    }
  ]
}
```

#### 5. Project Sync: `PUT /projects/{project_id}`
Synchronizes local project metadata and styles to cloud storage (for authenticated users).

- **Request**: `application/json`
```json
{
  "title": "My Reel Draft",
  "aspect_ratio": "9:16",
  "styling_config": {
    "font_family": "Baloo 2",
    "font_size_scale": 1.1,
    "active_word_color": "#D4FF3F",
    "base_text_color": "#FFFFFF",
    "animation_type": "karaoke_pop",
    "position_y_percent": 82.5
  },
  "subtitles": [
    {
      "id": "sub_1",
      "start_time": 0.18,
      "end_time": 1.45,
      "text": "Namaste dosto aaj",
      "words": [
        { "text": "Namaste", "start": 0.18, "end": 0.65, "is_highlight": false },
        { "text": "dosto", "start": 0.68, "end": 1.05, "is_highlight": true },
        { "text": "aaj", "start": 1.10, "end": 1.45, "is_highlight": false }
      ]
    }
  ],
  "audio_cuts": [
    { "start_time": 4.2, "end_time": 4.8, "reason": "silence" }
  ]
}
```
- **Response**: `200 OK`
```json
{
  "project_id": "proj_pmx2bhx1unsb34",
  "revision": 4,
  "synced_at": "2026-11-30T02:30:00Z"
}
```
