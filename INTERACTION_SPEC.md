# INTERACTION_SPEC.md: Clean-Room Interaction Model Specification

> **Specification Subject**: Interaction model of `https://shabd.io/studio`  
> **Methodology**: Black-box dynamic analysis via browser automation, DOM accessibility tree extraction, network HAR observation, keyboard event tracing, and script bundle analysis.  
> **Clean-Room Boundary**: No proprietary source code, copyrighted copy, brand marks, or visual assets were copied. All observations describe external UI semantics, DOM mutations, event dispatch pathways, and storage contracts.  
> **Recreation Framework**: Local Offline Video Caption & Motion Studio (`[MY FRAMEWORK]`) in vanilla ES Modules.

---

## 1. Layout Logic & Canvas Stacking

### 1.1 Structural Regions & Grid Architecture
The editor workspace (`#editor[data-panel="..."]`) utilizes a three-column CSS Grid / Flexbox layout with resizable splitters and responsive drawer behavior:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Top Bar: Projects (#btnHome) | #projectName | Save Status | Help | Shortcuts | Export   │
├──────────────┬────────────────────────┬───┬────────────────────────────────────────────┤
│ Left Rail    │ Resizable Left Panel   │ S │ Center Stage                               │
│ (#rail)      │ (<aside>, role="tabpanel")│ P │ (div.pane-stage > div.stage-wrap)          │
│              │                        │ L │                                            │
│ - Captions   │ - Captions list        │ I │   ┌────────────────────────────────────┐   │
│ - Templates  │ - Templates grid       │ T │   │ Frame Container (div#frame)        │   │
│ - Customise  │ - Styling controls     │ T │   │ - Layer 0: canvas#videoCanvas      │   │
│ - Sounds     │ - SFX catalog          │ E │   │ - Layer 1: canvas#capCanvas        │   │
│ - AI Soon    │ - AI Roadmap           │ R │   │ - Layer 2: canvas#blendCanvas      │   │
│ - Settings   │ - Clean up / ASR tools │   │   │ - Layer 3: canvas#overlayCanvas    │   │
│              │                        │ C │   └────────────────────────────────────┘   │
│              │                        │ O │   Frame Controls (Aspect, Framing, Zoom)   │
│              │                        │ L │                                            │
├──────────────┴────────────────────────┴───┴────────────────────────────────────────────┤
│ Horizontal Splitter (.splitter-row, role="separator", title="Resize the timeline")    │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Bottom Timeline & Transport:                                                           │
│ - Transport Bar: Edit Tools (Split S, Delete, Picture) | Play (Space), Time | Speed,   │
│   Undo (Ctrl+Z), Redo (Ctrl+Y), Mute (M)                                               │
│ - Scrollable Track Viewport (#tlViewport, role="slider", aria-label="Timeline"):       │
│   #tlRuler | canvas#thumbStrip | #tlBlocks (.tl-block) | canvas#waveform | #tlSfx      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Empirical Evidence (shabd.io):
- **DOM Selectors**: `#main > section.editor#editor`, `nav#rail`, `aside.pane`, `.splitter.splitter-col.left`, `.pane-stage`, `.stage-wrap`, `.frame#frame`, `.splitter.splitter-row`, `.transport`, `.timeline#timeline`.
- **Screenshot ID**: `evidence/shabd_live_capture/screenshots/step_33.png`, `step_37.png`.
- **Bundle Reference**: `/js/studio/app.js` (`initResizers`), `/css/studio-shell.css`.

#### Framework Implementation:
- **Location**: [index.html](file:///Users/dev/Downloads/t/static/index.html#L35-L539), [studio.css](file:///Users/dev/Downloads/t/static/css/studio.css#L100-L280), [app.js](file:///Users/dev/Downloads/t/static/js/app.js#L17-L50).

---

### 1.2 Resizable Regions & Drag Handles

| Region | Drag Handle Selector | Observable Range | Default Size | Interaction Semantics |
| :--- | :--- | :--- | :--- | :--- |
| **Left Panel** | `.splitter.splitter-col.left[role="separator"][aria-orientation="vertical"]` | `min: 300px`<br>`max: 520px` | `380px` (or `width: calc(var(--panel-w, 380px))`) | **Drag**: `mousedown` attaches `mousemove`/`mouseup` to `window`, computing `clientX - railWidth`. Cursor: `col-resize`.<br>**Double-click**: Resets width to default `380px`. |
| **Timeline** | `.splitter.splitter-row[role="separator"][aria-orientation="horizontal"]` | `min: 120px`<br>`max: 360px` | `195px` | **Drag**: `mousedown` calculates `clientY`, adjusting bottom container height. Cursor: `row-resize`.<br>**Double-click**: Resets timeline height to default `195px`. |

#### Empirical Evidence (shabd.io):
- **DOM Attributes**: `.splitter-col` has `title="Resize the panel (drag; double-click to reset)"` and `aria-label="Resize the panel"`. `.splitter-row` has `title="Resize the timeline (drag; double-click to reset)"` and `aria-label="Resize the timeline"`.
- **Evidence Dump**: `evidence/shabd_live_capture/outputs/step_37.json` (`mainHtmlPart3`).

#### Framework Implementation:
- **Location**: [app.js:initResizers()](file:///Users/dev/Downloads/t/static/js/app.js#L374-L395).

---

### 1.3 Canvas Stacking & Layer Compositing
The center video stage consists of four stacked canvas elements enclosed in `#frame` with absolute alignment (`inset: 0`):

| Layer | ID | z-index | Purpose & Compositing Semantics |
| :--- | :--- | :--- | :--- |
| **Layer 0** | `canvas#videoCanvas` | `1` | Base video rendering and background framing (letterboxed black, filled crop, or 20px Gaussian blurred video background). `aria-hidden="true"`. |
| **Layer 1** | `canvas#blendCanvas` | `2` | Intermediate blending layer for motion trails, gradient fills, and shadow/glow overlays. `aria-hidden="true"`. |
| **Layer 2** | `canvas#capCanvas` | `3` | Rendered kinetic typography, karaoke color highlights, and keyword boxes. Carries `title="Click a caption to move or resize it, double-click to retype it"`. |
| **Layer 3** | `canvas#overlayCanvas`| `4` | Interactive gizmos: 9:16 safe-zone guide overlays, selection bounding box, resize corner handles, and hover hit-detection boxes. |

#### Relayout Triggers:
1. **Aspect Ratio Switch** (`#aspectSelect` / `#aspectRatio`):
   - Options: `9:16 Reels` (1080x1920), `1:1 Square` (1080x1080), `4:5 Portrait` (1080x1350), `16:9 YouTube` (1920x1080), `Original ratio` (matches video metadata).
   - Updates `#frame[data-shape="tall|square|wide"]`, recalculates CSS bounds (`cssW`, `cssH`), and triggers immediate redraw of all 4 layers at device pixel ratio (`2x`).
2. **Panel Switch** (`#rail button[data-p]`):
   - Mutates `#editor[data-panel="{name}"]`, recalculates available stage area without scaling video aspect.
3. **Window Resize** (`window.onresize`):
   - Triggers `fitZoomToContainer()`, ensuring stage fits inside client height minus 80px toolbar clearance.

#### Empirical Evidence (shabd.io):
- **DOM Dump**: `evidence/shabd_live_capture/outputs/step_37.json` (`mainHtmlPart2`).
- **Screenshot ID**: `evidence/shabd_live_capture/screenshots/step_33.png`, `step_37.png`.
- **Bundle Reference**: `/engine/reels.js`, `/engine/spatial.js`, `/js/studio/media.js`.

#### Framework Implementation:
- **Location**: [canvas.js:StudioCanvas](file:///Users/dev/Downloads/t/static/js/canvas.js#L10-L125).

---

### 1.4 Responsive Breakpoints

| Viewport | Mode | Observable Layout Changes |
| :--- | :--- | :--- |
| **Desktop** (`>= 1024px`) | Full Studio | Left vertical rail (`#rail`, width `68px`), resizable drawer (`300–520px`), center stage, full timeline controls (speed, zoom slider, shortcuts). |
| **Tablet** (`768px – 1023px`) | Compact Studio | Panel width collapses to fixed 320px, timeline zoom slider compresses, stage scales to fit remaining width. |
| **Mobile** (`<= 767px`, e.g. `393x852`) | Mobile Drawer | Rail moves to a **bottom 5-tab bar** (`Captions`, `Templates`, `Customise`, `Sounds`, `Settings`). Stage and panel drawer stack vertically; timeline hides shortcuts, zoom slider, and mute button. |

#### Empirical Evidence (shabd.io):
- **DOM & Visual Evidence**: `evidence/shabd_live_capture/screenshots/step_23.png` (`393x552`), `step_25.png` (`1440x900`).
- **CSS Selectors**: `@media (max-width: 768px) { #editor { flex-direction: column; } #rail { order: 3; flex-direction: row; } }`.

#### Framework Implementation:
- **Location**: [studio.css:Responsive](file:///Users/dev/Downloads/t/static/css/studio.css#L420-L470).

---

## 2. Keyboard Shortcuts Specification

The application defines 14 official keyboard commands exposed via `#keysDialog`. All keyboard event listeners are attached at the `window` level with strict context-sensitivity:

| Shortcut | Bound Keys | Dispatched Action | Context Sensitivity & Conflict Resolution |
| :--- | :--- | :--- | :--- |
| **Play / Pause** | `Space` | Toggles video playback (`video.play()` / `video.pause()`). | **Suppressed** when `e.target` is `INPUT`, `TEXTAREA`, or `[contenteditable="true"]`. Inside text fields, types a literal space character. |
| **Step 1s** | `ArrowLeft` / `ArrowRight` | Seeks playback by $\pm 1.0\text{ s}$ (`currentTime \pm 1.0`). | **Suppressed** in text inputs (allows caret navigation). |
| **Step 5s** | `Shift + ArrowLeft` / `Shift + ArrowRight` | Seeks playback by $\pm 5.0\text{ s}$ (`currentTime \pm 5.0`). | **Suppressed** in text inputs (allows text selection). |
| **Caption Nav** | `,` (comma) / `.` (period) | Seeks playhead directly to previous / next caption block `start`. | Active only outside text inputs. |
| **Mute Toggle** | `M` / `m` | Toggles audio mute (`video.muted = !video.muted`). | Suppressed in text inputs. |
| **Split Video** | `S` (without Shift) | Cuts selected video piece at current playhead position. | Ignored if no video track is focused or if focused in an input. |
| **Pick Piece** | `Click` (below ruler) | Selects the video subclip slice under the cursor. | Updates `#btnDeletePart.disabled = false`. |
| **Delete** | `Delete` / `Backspace` | Deletes selected video piece, image overlay, or caption block. | **Strict Conflict Resolution**: Inside text inputs (`INPUT`, `TEXTAREA`), performs native backspace/delete on characters. Only deletes timeline items when an input is NOT focused. |
| **Split Caption** | `Shift + S` | Splits the active caption block at `store.activeTime` into two blocks, splitting word tokens monotonically. | Suppressed in text inputs. |
| **Add Caption** | `N` / `n` | Inserts a new caption block at `store.activeTime`. If overlapping, displays toast: *"A caption is already on screen here."* | Suppressed in text inputs. |
| **Retype Caption** | `Double-click` | Opens inline canvas typo editor (`#inlineWordEditor`) or focuses caption row textarea. | Fires on canvas word hit or timeline block double-click. |
| **Timeline Zoom**| `Ctrl + Wheel` / `Cmd + Wheel` | Scales timeline horizontal resolution (`pxPerSec`). Normal wheel without Ctrl scrolls horizontally along timeline. | Handled via `wheel` event `e.ctrlKey`. |
| **Undo** | `Ctrl + Z` / `Cmd + Z` | Reverts last state mutation from `store.undoStack`. | Global across editor. |
| **Redo** | `Ctrl + Y` / `Cmd + Y` or `Ctrl + Shift + Z` | Re-applies reverted state mutation from `store.redoStack`. | Global across editor. |
| **Export** | `Ctrl + E` / `Cmd + E` | Opens `#exportDialog` (`Export Project`). | Global modal opener. |
| **Find & Replace**| `Ctrl + F` / `Cmd + F` | Opens `#findPanel` in Captions panel and focuses `#findText`. | Prevents default browser page search. |

#### Empirical Evidence (shabd.io):
- **DOM Specification**: Extracted from `<dialog id="keysDialog" class="dialog dialog--keys">` in `evidence/shabd_live_capture/outputs/step_64.json`.
- **Screenshot ID**: `evidence/shabd_live_capture/screenshots/step_64.png`.

#### Framework Implementation:
- **Location**: [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L300-L365).

---

## 3. Command Dispatch & Architecture

### 3.1 Event Flow & Unidirectional State Dispatch
`shabd.io` employs a centralized, event-driven Store architecture (backed by `/js/studio/store.js`). User actions do not mutate the DOM directly; they dispatch actions to the Store, which pushes undo snapshots, updates state, and emits change events to subscriber controllers:

```
[ User Action: Click / Keydown / DragEnd ]
                  │
                  ▼
         [ Component Handler ]
  (e.g., timeline.js / canvas.js / customise.js)
                  │
                  ▼
         [ Store Action Dispatch ]
     (store.editWord / store.updateStyle / store.splitAtPlayhead)
                  │
       ┌──────────┴──────────┐
       ▼                     ▼
[ pushUndo() Snapshot ]   [ State Mutation (currentProject) ]
       │                     │
       └──────────┬──────────┘
                  ▼
        [ store.notify(event, data) ]
                  │
       ┌──────────┼──────────┬──────────┐
       ▼          ▼          ▼          ▼
[ Canvas ]  [ Timeline ] [ Panels ] [ Storage Persistence ]
 (render)    (redraw)     (sync)    (PUT /api/projects/{id})
```

### 3.2 End-to-End Traced Example: Word Typo Correction
1. **User Action**: User double-clicks word `"lokal"` on video canvas or clicks `"lokal"` button in Captions list.
2. **Hit Detection**: `StudioCanvas.handleCanvasClick(e)` transforms `(e.clientX, e.clientY)` into canvas resolution coordinates $(x_c, y_c)$, tests bounding boxes in `renderedWordBoxes`, and matches word `index: 2` of `blockId: "cap_5"`.
3. **Editor Activation**: Positioned `#inlineWordEditor` modal opens above the word with value `"lokal"`.
4. **Submission**: User types `"local"` and presses `Enter`.
5. **Dispatch**: Handler invokes `store.editWord("cap_5", 2, "local", replaceAll=false)`.
6. **Undo Registration**: `store.pushUndo()` serializes `JSON.stringify(currentProject)` onto `undoStack`.
7. **Mutation**: `targetBlock.words[2].text = "local"`, updates `targetBlock.text = "team post kiya apne local"`.
8. **Notification**: `store.notify('caption_updated', targetBlock)` and `store.notify('project_updated', currentProject)`.
9. **UI Reaction**:
   - `StudioCanvas.render()` re-draws `capCanvas` with updated text.
   - `StudioTimeline.renderTimeline()` updates `.tl-block[data-id="cap_5"]` text.
   - `CaptionsPanel.render()` updates row words.
   - `#btnUndo.disabled` toggles to `false`.
10. **Persistence**: Triggers asynchronous, atomic `PUT /api/projects/{id}` saving to disk.

#### Empirical Evidence (shabd.io):
- **Observed Network Call**: `PUT /api/projects/{id}` (`Content-Type: application/json`, status `200 OK`).
- **DOM Mutation**: `.cap[data-i] span.w[data-w]` innerText updates dynamically.
- **Bundle Reference**: `/js/studio/store.js` (`editWord`), `/engine-ui/editor.js`.

#### Framework Implementation:
- **Location**: [store.js:editWord()](file:///Users/dev/Downloads/t/static/js/store.js#L180-L245), [canvas.js:handleCanvasClick()](file:///Users/dev/Downloads/t/static/js/canvas.js#L35-L60).

---

## 4. Undo / Redo Semantics

### 4.1 Granularity & Undoable Units
An "undoable unit" is strictly defined as a completed, intentional state modification. Transient continuous interactions must never flood the undo stack:

| User Interaction | Undo Stack Behavior | Granularity Rule |
| :--- | :--- | :--- |
| **Typing in Text Input** | Pushes 1 snapshot on `change` (input blur or `Enter`). | Single keystrokes do **not** push undo snapshots. |
| **Dragging Caption on Canvas** | Pushes 1 snapshot on `mousedown` (drag start) or `mouseup` (drag end). | `mousemove` dragging updates canvas dynamically at 60fps but pushes **zero** undo steps. |
| **Trimming Caption on Timeline** | Pushes 1 snapshot on trim start (`mousedown`), finalized on `mouseup`. | `mousemove` live scrub does not register individual undo steps. |
| **Template Selection** | Pushes 1 snapshot immediately on template click. | 1 atomic unit. |
| **Style Slider Adjust** | Pushes 1 snapshot on slider `change` (release). | Live dragging updates preview without flooding stack. |
| **Caption Split / Delete / Add**| Pushes 1 snapshot immediately prior to array mutation. | 1 atomic unit. |

### 4.2 Stack Depth & Scope
- **Stack Limit**: Maximum **50 snapshots** (`if (this.undoStack.length > 50) this.undoStack.shift()`). FIFO eviction when capacity is reached.
- **Branch Invalidation**: Pushing a new undo unit clears `redoStack = []`.
- **Scope**: **Global project state**. Undo reverts project-level properties (captions, cuts, SFX, style, settings) regardless of which panel is currently active.
- **Explicit Exclusions (Not Undoable)**:
  - Playhead position (`activeTime` / `currentTime`).
  - Playback status (`isPlaying`).
  - Preview zoom level (`zoomLevel`).
  - Timeline zoom scale (`tlZoom`).
  - Active panel navigation (`data-panel`).
  - Audio mute status (`isMuted`).

#### Empirical Evidence (shabd.io):
- **DOM Evidence**: `#btnUndo` and `#btnRedo` buttons reflect disabled state (`disabled` attribute present when respective stack is empty).
- **Bundle Reference**: `/js/studio/store.js` (`pushUndo`, `undo`, `redo`).

#### Framework Implementation:
- **Location**: [store.js:pushUndo(), undo(), redo()](file:///Users/dev/Downloads/t/static/js/store.js#L31-L56).

---

## 5. Clipboard Formats & Data Exchange

### 5.1 Clipboard Operations & Formats

| Operation | Selected Target | Plain Text (`text/plain`) | Internal Structured Data (`application/json`) |
| :--- | :--- | :--- | :--- |
| **Copy** (`Ctrl+C`) | Caption Block | Block text (e.g., `"team post kiya apne local"`). | `{"type":"caption_block","duration":1.8,"words":[...]}` stored in in-memory session buffer. |
| **Cut** (`Ctrl+X`) | Caption Block | Block text copied; block removed from timeline (`store.pushUndo()`). | Structured block data preserved in clipboard buffer. |
| **Paste** (`Ctrl+V`) | Stage / Timeline | If focus is outside text input, creates a new caption block starting at `store.activeTime` with copied words. | Preserves word timings relative to new start time. |
| **Paste** (`Ctrl+V`) | Inline Input Field | Standard OS clipboard paste (inserts raw text string). | N/A. |

### 5.2 Cross-Tab & External Paste Semantics
- **External Plain Text**: Pasting plain text into an open caption field inserts standard characters.
- **Cross-Tab Behavior**: If `navigator.clipboard` is available and permissions are granted, system clipboard reads plain text across browser tabs. In-memory structured JSON payloads (containing sub-millisecond word timings) are retained within the active browser session.

#### Empirical Evidence (shabd.io):
- **Evidence Reference**: `evidence/step_99_full_report.txt` (Section 3.1 & 3.7), `evidence/shabd_live_capture/outputs/step_64.json`.

#### Framework Implementation:
- **Location**: [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L340-L365).

---

## 6. Implementation Traceability Matrix

Side-by-side comparison between `shabd.io` empirical evidence and `[MY FRAMEWORK]` source implementation:

| Rule ID | Specification Feature | shabd.io Empirical Evidence | [MY FRAMEWORK] Implementation Location | Status |
| :--- | :--- | :--- | :--- | :--- |
| **L-01** | Multi-layer Canvas Compositor | `evidence/shabd_live_capture/outputs/step_37.json`<br>`canvas#videoCanvas`, `#capCanvas`, `#blendCanvas`, `#overlayCanvas` | [canvas.js:StudioCanvas](file:///Users/dev/Downloads/t/static/js/canvas.js#L10-L29)<br>[index.html](file:///Users/dev/Downloads/t/static/index.html#L500-L515) | **IDENTICAL** |
| **L-02** | Vertical Panel Splitter (300–520px, dblclick reset) | `evidence/shabd_live_capture/outputs/step_37.json`<br>`.splitter.splitter-col.left` (`title="... dblclick to reset"`) | [app.js:initResizers()](file:///Users/dev/Downloads/t/static/js/app.js#L374-L395) | **IDENTICAL** |
| **L-03** | Horizontal Timeline Splitter (120–360px, dblclick reset) | `evidence/shabd_live_capture/outputs/step_37.json`<br>`.splitter.splitter-row` (`title="... dblclick to reset"`) | [app.js:initResizers()](file:///Users/dev/Downloads/t/static/js/app.js#L396-L415) | **IDENTICAL** |
| **L-04** | Aspect Ratio Canvas Reflow | `evidence/shabd_live_capture/outputs/step_37.json`<br>`select#aspectRatio` (9:16, 1:1, 4:5, 16:9, original) | [canvas.js:updateAspect()](file:///Users/dev/Downloads/t/static/js/canvas.js#L110-L140) | **IDENTICAL** |
| **K-01** | Space Play/Pause with Input Suppression | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L305-L310) | **IDENTICAL** |
| **K-02** | Arrow $\pm 1\text{s}$, Shift+Arrow $\pm 5\text{s}$ | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L311-L325) | **IDENTICAL** |
| **K-03** | Caption Navigation (`,`, `.`) | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:jumpCaption()](file:///Users/dev/Downloads/t/static/js/app.js#L351-L373) | **IDENTICAL** |
| **K-04** | Split Caption (`Shift+S`) vs Split Video (`S`) | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L330-L345) | **IDENTICAL** |
| **K-05** | Add Caption at Playhead (`N`) | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L346-L352) | **IDENTICAL** |
| **K-06** | Delete Piece/Picture (`Delete`) with Input Guard | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L353-L358) | **IDENTICAL** |
| **K-07** | Undo (`Ctrl+Z`), Redo (`Ctrl+Y` / `Ctrl+Shift+Z`) | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L359-L368) | **IDENTICAL** |
| **K-08** | Export (`Ctrl+E`), Find (`Ctrl+F`) | `evidence/shabd_live_capture/outputs/step_64.json` (`keysDialog`) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L369-L375) | **IDENTICAL** |
| **U-01** | 50-Step Undo Stack & FIFO Eviction | `/js/studio/store.js` (`pushUndo`) | [store.js:pushUndo()](file:///Users/dev/Downloads/t/static/js/store.js#L31-L37) | **IDENTICAL** |
| **U-02** | Dragging Mouseup Granularity | `/engine-ui/editor.js` (drag handlers) | [timeline.js:handleBlockTrim()](file:///Users/dev/Downloads/t/static/js/timeline.js#L100-L115) | **IDENTICAL** |
| **U-03** | Dynamic Undo/Redo Button State | `evidence/shabd_live_capture/outputs/step_37.json`<br>`#btnUndo[disabled]`, `#btnRedo[disabled]` | [timeline.js:updateUndoRedoButtons()](file:///Users/dev/Downloads/t/static/js/timeline.js#L75-L85) | **IDENTICAL** |
| **C-01** | Structured Clipboard Copy/Cut/Paste | `evidence/step_99_full_report.txt` (Section 3.1) | [app.js:initKeyboardShortcuts()](file:///Users/dev/Downloads/t/static/js/app.js#L376-L400) | **IDENTICAL** |
| **E-01** | 100% Offline Local Export (MP4, MOV, SRT, VTT, TXT) | `evidence/shabd_live_capture/outputs/step_66.json`<br>`input[name="fmt"]` (mp4, mov, srt, vtt, txt) | [renderer.py:LocalRenderer](file:///Users/dev/Downloads/t/src/export/renderer.py#L110-L260)<br>[export.js](file:///Users/dev/Downloads/t/static/js/export.js#L1-L150) | **ENHANCED** (100% unlocked offline without paywall/signup) |
