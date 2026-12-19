# Caption styles and preview art

I compared the short caption groups in [creator video stills](https://rareconnections.io/best-ai-caption-generators) with the use of bold text, active words and color in [Submagic’s Hormozi breakdown](https://www.submagic.co/blog/how-to-make-alex-hormozi-captions) and the range of motion in [Submagic’s animated captions](https://www.submagic.co/ai-caption). These are design references. They do not establish a ranking by views or prove that a style causes higher engagement.

- Impact and Punch use short uppercase phrases with a bright active word. Impact returns to the baseline quickly. Punch holds emphasis for the rest of the word.
- Highlight moves a colored background to the spoken word. Karaoke keeps previous words colored until the phrase ends. Spotlight isolates a single word at a time.
- Minimal reveals words as the speaker reaches them. Cinematic uses an italic face and a softer fade. Subtitles reveals each word against a dark background.
- Neon, Zoom, Rise and Bounce offer more pronounced motion. The word attack scales with the duration of the spoken word.

## Word animation

**Animate** separates the word entrance from the caption layout. The choices draw on [VEED’s subtitle effects](https://www.veed.io/tools/add-subtitles/animated-subtitles) and [Kapwing’s word-by-word highlighting](https://www.kapwing.com/resources/how-to-make-a-custom-karaoke-video-online-2/). The list is grouped by effect.

| Group | Choices |
| --- | --- |
| Basics | Pop, Bounce, Spring, Slam, Zoom in, Zoom out |
| Movement | Rise, Drop, Slide left, Slide right, Tilt, Flip, Shake, Stretch, Glitch |
| Reveals | Fade, Blur in, Typewriter, Wipe, Echo, Glow pulse |
| Emphasis | Highlight, Karaoke, Underline |

Choose **All words** first. Then select **Main font** or **Accent font** and choose an effect for that font across all caption lines. The panel displays the targeted face. A single-font style has only the first two controls. The settings stay with the project across style changes, including switching back to a previous pairing. For example, Studio Glow renders short solo cuts with Inter Tight ExtraBold, so they use the ExtraBold setting too.

**Follow all** removes the selected font override. **Default** keeps the preset motion even when another effect is selected for the rest of the video. **None** shows the word at its start time without an entrance transition. Choosing a new global effect clears all font overrides. **Reset** restores the preset defaults. Previewing an effect leaves the timeline untouched. Video exports use the saved effects. SRT and VTT retain text and timestamps only.

## Font pairs for English and Hinglish

OpusClip found animated captions in 78.6% of the clips in its viral tier. It recommends matching the pace of the animation to the speaker. The study covers clips processed by OpusClip, so the percentage may differ on other platforms. [OpusClip caption study](https://www.opus.pro/blog/why-viral-tiktoks-use-captions)

Submagic reports frequent use of Montserrat in exported captions. Captions supports choosing individual words to highlight. Both informed the decision to keep most words simple and emphasize one per phrase. [Submagic font analysis](https://www.submagic.co/blog/best-font-for-subtitle) · [Captions keyword controls](https://captions.ai/help/guides/engagement/highlight-keywords)

For gentler motion, Scribble borrows from handwritten design and Poetry pairs a bold sans serif with expressive serif lettering. Those are broader design trends. I found no reliable ranking of specific font pairs by video performance. [Adobe Express design trends](https://www.adobe.com/express/learn/blog/design-trends-2026) · [Canva design trends](https://www.canva.com/newsroom/news/design-trends-2026/)

| Preset | Supporting text + emphasis | Motion | Try it with |
| --- | --- | --- | --- |
| Studio Glow | Inter Tight Medium + ExtraBold | White words rise in sequence, then the phrase grows with a blue glow | Talking-head Shorts and tutorials |
| Editorial | Inter + Tinos Bold Italic | Words lift into place as spoken | Interviews and personal stories |
| Scribble | Inter + Kalam | An underline draws beneath the handwritten word | Vlogs and informal Hinglish |
| Poetry | Montserrat + Playfair Display | Two lines drift together and fade in | Travel clips and slower voiceovers |
| Echo | Inter + Bebas Neue | Each word rises with a cyan outline as spoken. The emphasized word gets a double trail. | Music and dance |
| Headline | Montserrat + Anton | A large word pops forward and settles | Fast hooks and sports |
| Tape | Bebas Neue + Montserrat | A bright strip sweeps across the word | Tips and tutorials |

The new default, **Studio Glow**, follows the talking-head captions in [Aasil Khan’s Short](https://www.youtube.com/shorts/6RUY_AbfytY). The font weights and timing are visual estimates. The preset uses Inter Tight under the [SIL Open Font License](../data/custom_fonts/InterTight-OFL.txt). Set the position to 54% and use two or three words per caption for the closest match. A phrase shorter than 0.7 seconds normally cuts between white words. Choosing a specific word in **Emphasis** forces the blue accent. The glow stays steady as the lettering grows.

Automatic emphasis works backward from the last word and skips common English and Roman Hindi words when possible. In “Ye video editing hai”, it picks “editing”. For a different reading, open **Timing and emphasis** on that caption and choose “video”. Short groups of two to four words leave more room for long keywords on vertical video.

## Artwork

The built-in image generation tool created a single original contact sheet. FFmpeg encoded it as [the local thumbnail sprite](../static/media/styles.jpg) and used the mountain still for the [sample clip](../static/media/sample.mp4). All text and motion are rendered separately by the app.

The generation prompt follows.

> A single full bleed photographic contact sheet for an app thumbnail sprite, landscape aspect ratio 3:2. Perfectly regular grid, exactly THREE columns by TWO rows, each of the 6 equally sized photographs is square with NO gaps, NO borders. No lettering or typography anywhere. Six distinct cinematic, realistic stills from modern short-form creator content, polished high contrast and vibrant natural color grading. In each photo main subject centered horizontally with their eyes in the top third; show their shoulders and leave bottom third darker. Top left: handsome 30-year-old Indian man dark curly hair short beard black t-shirt talking to a podcast mic, candid, dark warm amber wood slat studio with soft lamp. Top middle: young female travel vlogger in cream outfit with loose brown hair, candid smile at camera on sunny Italian coast with blue sea and cliffs in background. Top right: distant back view of lone tiny hiker in orange jacket looking at dramatic layered Alps at a peach and lavender sunset. Bottom left: Black male producer wearing headphones in a violet and blue neon recording studio, black tee, side view. Bottom middle: athletic young male runner in black tank top in golden orange backlight running along a road at sunset. Bottom right: modern Indian woman with dark hair in a bun wearing light shirt, at desk at home in bright olive green plant-filled interior, smiling to camera. No text, no watermarks, no icons, no gutters, exact grid.


## Sound design

[Submagic’s editor](https://care.submagic.co/en/article/how-to-add-sound-effects-1txg6i7/) pairs cue placement with text. [CapCut’s keyboard example](https://www.capcut.com/template-detail/iPhone-keyboard/7449218340016508221) uses a percussive typing rhythm. [Artlist’s reverse whoosh into impact](https://artlist.io/sfx/track/whooshes-and-transitions---whoosh-reverse-breathe-impact/52605) illustrates the lead-in before a hit. These are creative references. There is no cross-platform popularity ranking here. Capbox uses the 13 WAV effects already in the repository.

| Use | Start here | Timing |
| --- | --- | --- |
| Talking head | Natural mix, 15–20% | Emphasized words, at least 1.3 seconds apart |
| Fitness, rapid cuts | Impact mix, 10–16% | Caption starts, at least 1.7 seconds apart |
| Comedy, reactions | Playful mix, 12–18% | Spaced words, at least 1.1 seconds apart |
| A short typed list | Light Tap, 8–12% | Every word |
| Reveal or price | Crystal Chime or Solid Thud | Manually marked words |

Each mix rotates the sound and gain deterministically. Marked words override spacing. Open a line’s gear and pick **Emphasis** to mark a word. Switch back to Auto to clear it. Fast Swoosh starts 176 ms early and Deep Whoosh starts 224 ms early so the swell arrives with the text. The editor and renderer use the same event list. Effects are off by default. Keep the original speech easy to hear and use fewer cues when there is already music.


## Posters

The six pairs in [the reference carousel by Adarsh](https://in.pinterest.com/pin/893331276108587990/) appear in the same order under **Style → Posters**. Try two or three words per caption. The final emphasized word usually occupies the second line. Use the word timing controls to change emphasis. The layout measures the letters above and below the baseline to leave space for script flourishes.

| Preset | Reference pairing | Packaged pairing |
| --- | --- | --- |
| Peace | Open Sauce Sans + Peace Sans | Open Sauce Sans SemiBold + Peace Sans |
| Tempting | Inter + Tempting | Inter Bold + Italianno |
| Berthold | Recoleta + Berthold | DM Serif Display + Lilita One |
| Sailors | Proxima Nova Condensed + Sailors | Roboto Condensed Bold + Bebas Neue |
| Cooper | Avant Garde Gothic + Cooper BT | Poppins Bold + Caprasimo |
| Citadel | Citadel Script + Helvetica Now | Pinyon Script + Inter Tight ExtraBold |

The browser app tries supported local names for faces that are absent from the package. If the browser cannot load an installed face, the editor names the bundled substitute under the selected style. A project opened on another computer can look different. The Python editor uses the packaged column in both preview and export. The new browser fonts load on demand. A link such as `/studio/?style=peace` opens the corresponding preset.

Sources include [Open Sauce Sans](https://github.com/marcologous/Open-Sauce-Fonts), [Peace Sans](https://www.dafont.com/peace-sans.font) and [Google Fonts](https://github.com/google/fonts/tree/main/ofl). Font notices are included in the static build under `media/fonts/`. No Pinterest images are included.
