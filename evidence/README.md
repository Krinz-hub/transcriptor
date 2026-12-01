# Evidence Inventory: shabd.io/studio Black-Box Capture

This directory contains the complete empirical evidence captured from `https://shabd.io/studio` as an anonymous guest visitor across the projects hub, studio editor, and export dialog.

## 1. Directory Structure

```
evidence/
├── README.md                      # This inventory document
├── step_99_full_report.txt        # Full architectural, storage, DOM, and network inventory
├── step_99_report.txt             # Summary report of black-box findings
├── shabd_live_capture/
│   ├── outputs/                   # 58 JSON step outputs and HUD accessibility trees
│   └── screenshots/               # 28 Full-resolution PNG screenshots
└── eval/                          # Objective speech transcription eval clips and references
```

## 2. Key Empirical Artifacts

### A. Layout & Stages
- `outputs/step_25.json`: Viewport 1440x900, HTML classes, head links, head meta, network summary.
- `outputs/step_33.json`: Studio Editor DOM structure, panel containers, form controls.
- `outputs/step_37.json`: Editor layout, multi-layer canvas stack (`#videoCanvas`, `#capCanvas`, `#blendCanvas`, `#overlayCanvas`), splitters (`.splitter-col`, `.splitter-row`).
- `screenshots/step_23.png`: Mobile breakpoint (`393x552`) layout.
- `screenshots/step_25.png`: Desktop breakpoint (`1440x900`) projects hub.
- `screenshots/step_33.png`: Studio Editor default state.
- `screenshots/step_37.png`: Resizable panel & center stage.

### B. Controls & Menus
- `outputs/step_43.json`: Find & replace DOM, caption options menu, word popover.
- `outputs/step_49.json`: Customise panel, controls, sliders.
- `outputs/step_53.json`: Typography, spacing, effects, animation selectors.
- `outputs/step_57.json`: Sounds panel with 627 CC0 sound effects.
- `outputs/step_59.json`: AI Soon roadmap & Settings panel.
- `outputs/step_76.json`: Canvas interaction, inline editor, "+ Add", SFX timeline.

### C. Shortcuts & Modals
- `outputs/step_64.json`: Complete Keyboard shortcuts modal (`#keysDialog`, 14 shortcuts), Help modal, Export dialog.
- `outputs/step_66.json`: Export format radios (`mp4`, `mov`, `srt`, `vtt`, `txt`), subclip range options.
- `screenshots/step_64.png`: Keyboard shortcuts dialog.
- `screenshots/step_66.png`: Export Project dialog options.
