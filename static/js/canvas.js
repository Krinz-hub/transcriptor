/**
 * Multi-layer Canvas Compositor.
 * Spec Reference: Section 2.2 (Center Stage & Canvas Stack).
 * Handles Layer 0 (Blur Framing Canvas), Layer 1 (Hardware-Accelerated Video),
 * Layer 2 (Captions & Motion Canvas), Layer 3 (Overlay & Gizmos Canvas).
 */

import { store } from './store.js';

export class StudioCanvas {
  constructor() {
    this.container = document.getElementById('canvasContainer');
    this.video = document.getElementById('playerVideo');
    this.blendCanvas = document.getElementById('blendCanvas');
    this.capCanvas = document.getElementById('capCanvas');
    this.overlayCanvas = document.getElementById('overlayCanvas');
    this.safeZoneGuide = document.getElementById('safeZoneGuide');

    this.blendCtx = this.blendCanvas.getContext('2d');
    this.capCtx = this.capCanvas.getContext('2d');
    this.overlayCtx = this.overlayCanvas.getContext('2d');

    this.zoomLevel = 1.0;
    this.safeZoneVisible = true;
    this.aspect = { w: 1080, h: 1920, cssW: 320, cssH: 568 };
    this.renderedWordBoxes = [];

    this.initEvents();
  }

  initEvents() {
    // Interactive typo hit-detection & click-to-edit directly on canvas
    if (this.overlayCanvas) {
      this.overlayCanvas.addEventListener('mousemove', (e) => this.handleCanvasHover(e));
      this.overlayCanvas.addEventListener('mouseleave', () => this.clearCanvasHover());
      this.overlayCanvas.addEventListener('click', (e) => this.handleCanvasClick(e));
    }
    store.subscribe((event, data) => {
      if (event === 'project_loaded') {
        this.loadMedia(data.media_url);
        this.updateAspect(data.aspect_ratio || '9:16');
        this.fitZoomToContainer();
      } else if (event === 'time_updated') {
        this.syncVideoTime(data);
        if (!store.isPlaying) {
          this.render();
        }
      } else if (event === 'style_updated' || event === 'project_updated') {
        this.render();
      }
    });

    document.getElementById('aspectSelect').addEventListener('change', (e) => {
      this.updateAspect(e.target.value);
      if (store.currentProject) {
        store.currentProject.aspect_ratio = e.target.value;
        store.saveProject();
      }
    });

    document.getElementById('framingSelect').addEventListener('change', (e) => {
      if (store.currentProject) {
        store.currentProject.framing = e.target.value;
        this.applyFraming(e.target.value);
        this.render();
        store.saveProject();
      }
    });

    document.getElementById('btnSafeZone').addEventListener('click', () => {
      this.safeZoneVisible = !this.safeZoneVisible;
      this.safeZoneGuide.style.display = this.safeZoneVisible ? 'block' : 'none';
    });

    document.getElementById('btnZoomIn').addEventListener('click', () => this.setZoom(this.zoomLevel + 0.1));
    document.getElementById('btnZoomOut').addEventListener('click', () => this.setZoom(this.zoomLevel - 0.1));

    // Video frame seek & time listeners
    if (this.video) {
      this.video.addEventListener('seeked', () => this.render());
      this.video.addEventListener('loadedmetadata', () => {
        this.applyFraming(store.currentProject ? store.currentProject.framing : 'fit');
        this.render();
      });
    }
  }

  setZoom(val) {
    this.zoomLevel = Math.max(0.5, Math.min(2.0, val));
    document.getElementById('zoomLevel').textContent = `${Math.round(this.zoomLevel * 100)}%`;
    this.updateContainerDimensions();
  }

  fitZoomToContainer() {
    const stage = document.querySelector('.canvas-stage');
    if (!stage || !this.aspect || !this.aspect.cssH) return;
    const availH = stage.clientHeight - 80;
    if (availH > 100) {
      const bestZoom = Math.max(0.5, Math.min(1.0, Math.floor((availH / this.aspect.cssH) * 10) / 10));
      this.setZoom(bestZoom);
    }
  }

  updateAspect(ratio) {
    const map = {
      '9:16': { w: 1080, h: 1920, cssW: 320, cssH: 568 },
      '1:1': { w: 1080, h: 1080, cssW: 440, cssH: 440 },
      '4:5': { w: 1080, h: 1350, cssW: 380, cssH: 475 },
      '16:9': { w: 1920, h: 1080, cssW: 568, cssH: 320 },
      'original': { w: 1080, h: 1920, cssW: 320, cssH: 568 }
    };
    this.aspect = map[ratio] || map['9:16'];

    // Set internal canvas resolution
    [this.blendCanvas, this.capCanvas, this.overlayCanvas].forEach(c => {
      if (c) {
        c.width = this.aspect.w;
        c.height = this.aspect.h;
      }
    });

    this.updateContainerDimensions();
    const aspectSel = document.getElementById('aspectSelect');
    if (aspectSel) aspectSel.value = ratio;
    this.render();
  }

  updateContainerDimensions() {
    if (this.container) {
      this.container.style.width = `${Math.round(this.aspect.cssW * this.zoomLevel)}px`;
      this.container.style.height = `${Math.round(this.aspect.cssH * this.zoomLevel)}px`;
    }
  }

  loadMedia(url) {
    if (!this.video) return;
    if (this.video.src !== url && !this.video.src.endsWith(url)) {
      this.video.src = url;
      this.video.load();
    }
  }

  applyFraming(framing) {
    if (!this.video) return;
    if (framing === 'fill') {
      this.video.classList.add('fill');
    } else {
      this.video.classList.remove('fill');
    }
    const framingSel = document.getElementById('framingSelect');
    if (framingSel) framingSel.value = framing || 'fit';
  }

  syncVideoTime(time) {
    if (!this.video) return;
    // Only seek video if paused or delta is significant to prevent stutter during playback
    if (!store.isPlaying || Math.abs(this.video.currentTime - time) > 0.25) {
      this.video.currentTime = time;
    }
  }

  getCanvasCoords(e) {
    if (!this.capCanvas) return null;
    const rect = this.capCanvas.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return null;
    const scaleX = this.aspect.w / rect.width;
    const scaleY = this.aspect.h / rect.height;
    return {
      cx: (e.clientX - rect.left) * scaleX,
      cy: (e.clientY - rect.top) * scaleY,
      clientX: e.clientX,
      clientY: e.clientY,
      scaleX,
      scaleY,
      rect
    };
  }

  findWordAtCanvas(cx, cy) {
    if (!this.renderedWordBoxes || this.renderedWordBoxes.length === 0) return null;
    return this.renderedWordBoxes.find(wb => {
      return (
        cx >= wb.box.x - 14 &&
        cx <= wb.box.x + wb.box.w + 14 &&
        cy >= wb.box.y - 14 &&
        cy <= wb.box.y + wb.box.h + 14
      );
    });
  }

  handleCanvasHover(e) {
    const coords = this.getCanvasCoords(e);
    if (!coords) return;
    const hit = this.findWordAtCanvas(coords.cx, coords.cy);

    if (hit) {
      if (this.container) this.container.style.cursor = 'pointer';
      this.overlayCtx.clearRect(0, 0, this.aspect.w, this.aspect.h);
      this.overlayCtx.save();
      this.overlayCtx.setLineDash([8, 6]);
      this.overlayCtx.strokeStyle = 'rgba(212, 255, 63, 0.9)';
      this.overlayCtx.lineWidth = 4;
      this.overlayCtx.strokeRect(hit.box.x - 6, hit.box.y - 6, hit.box.w + 12, hit.box.h + 12);
      this.overlayCtx.restore();
    } else {
      this.clearCanvasHover();
    }
  }

  clearCanvasHover() {
    if (this.container) this.container.style.cursor = 'default';
    if (this.overlayCtx) {
      this.overlayCtx.clearRect(0, 0, this.aspect.w, this.aspect.h);
    }
  }

  handleCanvasClick(e) {
    const coords = this.getCanvasCoords(e);
    if (!coords) return;
    const hit = this.findWordAtCanvas(coords.cx, coords.cy);
    if (hit) {
      // Pause video if playing
      if (store.isPlaying) {
        store.setPlaying(false);
        if (this.video) this.video.pause();
      }
      const wordScreenX = coords.rect.left + (hit.box.x + hit.box.w / 2) / coords.scaleX;
      const wordScreenY = coords.rect.top + hit.box.y / coords.scaleY;

      if (window.openTypoEditor) {
        window.openTypoEditor({
          block: hit.block,
          wordItem: hit.wordItem,
          wordIdx: hit.wordIdx,
          posX: wordScreenX,
          posY: wordScreenY
        });
      }
    }
  }

  render() {
    if (!store.currentProject) return;

    const w = this.aspect.w;
    const h = this.aspect.h;
    const style = store.currentProject.style || {};
    const framing = store.currentProject.framing || 'fit';

    // Clear dynamic layers & reset interactive hit boxes
    this.renderedWordBoxes = [];
    this.capCtx.clearRect(0, 0, w, h);
    this.overlayCtx.clearRect(0, 0, w, h);

    // 1. Layer 0: Background Framing (Blur)
    if (framing === 'blur' && this.video && this.video.readyState >= 2) {
      this.blendCtx.clearRect(0, 0, w, h);
      this.blendCtx.save();
      this.blendCtx.filter = 'blur(28px) brightness(0.65)';
      this.blendCtx.drawImage(this.video, -20, -20, w + 40, h + 40);
      this.blendCtx.restore();
    } else {
      this.blendCtx.clearRect(0, 0, w, h);
    }

    // 2. Layer 2: Captions Layer
    const currentTime = (this.video && !this.video.paused) ? this.video.currentTime : store.activeTime;
    const timingShift = ((style.timing_shift_ms || 0) / 1000.0);
    const effectiveTime = currentTime + timingShift;

    const blocks = store.currentProject.caption_blocks || [];
    // Smooth block bridging: bridge micro-pauses (< 350ms) to prevent flicker
    const activeBlock = blocks.find((b, idx) => {
      const nextB = blocks[idx + 1];
      const blockEnd = (nextB && (nextB.start - b.end) < 0.35) ? nextB.start : b.end;
      return effectiveTime >= b.start && effectiveTime <= blockEnd;
    });

    if (activeBlock) {
      this.drawCaptionBlock(activeBlock, style, effectiveTime, w, h);
    }

    // 3. Attention Hook Banner (if configured)
    if (style.hook_text && currentTime <= (style.hook_duration || 3.0)) {
      this.drawHookBanner(style.hook_text, style.hook_style, w, h);
    }

    // 4. Progress Bar (if enabled)
    if (style.progress_bar && store.currentProject.duration > 0) {
      const prog = Math.min(1.0, currentTime / store.currentProject.duration);
      this.capCtx.fillStyle = style.progress_color || '#d4ff3f';
      this.capCtx.fillRect(0, h - 14, w * prog, 14);
    }
  }

  drawCaptionBlock(block, style, time, w, h) {
    const ctx = this.capCtx;
    const fontName = style.font_family || 'Baloo 2';
    const fontSize = Math.round(52 * (style.font_size || 100) / 100.0);
    const posY = Math.round(h * ((style.position_y || 80) / 100.0));
    const textCase = style.text_case || 'default';

    const transformCase = (t) => {
      if (!t) return '';
      if (textCase === 'upper') return t.toUpperCase();
      if (textCase === 'lower') return t.toLowerCase();
      return t;
    };

    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = `800 ${fontSize}px "${fontName}", sans-serif`;

    const words = block.words || [];
    if (words.length > 0) {
      // Calculate word metrics with original index preservation
      const wordMetrics = words.map((wItem, idx) => {
        const displayText = transformCase(wItem.text);
        return {
          ...wItem,
          displayText,
          wordIdx: idx,
          width: ctx.measureText(displayText + ' ').width
        };
      });

      // Wrap words into lines based on safe margin (84% of canvas width)
      const maxLineWidth = w * 0.84;
      const lines = [];
      let currentLine = [];
      let currentLineWidth = 0;

      for (const item of wordMetrics) {
        if (currentLine.length > 0 && currentLineWidth + item.width > maxLineWidth) {
          lines.push({ words: currentLine, width: currentLineWidth });
          currentLine = [item];
          currentLineWidth = item.width;
        } else {
          currentLine.push(item);
          currentLineWidth += item.width;
        }
      }
      if (currentLine.length > 0) {
        lines.push({ words: currentLine, width: currentLineWidth });
      }

      const lineHeight = Math.round(fontSize * 1.25);
      const startY = posY - ((lines.length - 1) * lineHeight) / 2;

      lines.forEach((line, lineIdx) => {
        const lineY = startY + lineIdx * lineHeight;
        let curX = (w - line.width) / 2;

        for (const item of line.words) {
          const nextWord = wordMetrics[item.wordIdx + 1];
          // Word stays actively highlighted from its start until the next word begins
          const wordEnd = nextWord ? nextWord.start : Math.max(item.end, block.end);
          const isSpoken = time >= item.start && time < wordEnd;
          const isHighlight = item.is_highlight || false;

          // Track interactive canvas hit-detection box
          this.renderedWordBoxes.push({
            block,
            wordItem: item,
            wordIdx: item.wordIdx,
            text: item.text,
            box: {
              x: curX,
              y: lineY - lineHeight / 2,
              w: item.width,
              h: lineHeight
            }
          });

          // Kinetic Motion Animation computation
          const animType = style.animation || 'pop';
          const wordDuration = Math.max(0.12, (item.end || (item.start + 0.3)) - item.start);
          const progress = Math.min(1.0, Math.max(0.0, (time - item.start) / wordDuration));

          let scale = 1.0;
          let animOffsetY = 0;
          let glowBonus = 0;

          if (isSpoken) {
            if (animType === 'pop' || animType === 'bounce') {
              if (progress < 0.45) {
                scale = 1.0 + 0.16 * Math.sin((progress / 0.45) * Math.PI);
              }
            } else if (animType === 'hormozi') {
              scale = 1.12;
              animOffsetY = -5;
            } else if (animType === 'glow_pulse' || animType === 'neon_glow') {
              glowBonus = 16 * Math.sin(progress * Math.PI);
              scale = 1.0 + 0.04 * Math.sin(progress * Math.PI);
            } else if (animType === 'slide_up') {
              if (progress < 0.4) {
                animOffsetY = -7 * (1 - Math.pow(1 - progress / 0.4, 2));
              } else {
                animOffsetY = -7;
              }
            } else if (animType === 'zoom_in') {
              scale = 0.94 + 0.12 * Math.min(1.0, progress * 1.5);
            }
          }

          // Color selection: Active karaoke > Keyword highlight > Base text
          let fill = style.text_color || '#FFFFFF';
          let shadowBlurVal = Math.round((style.shadow_percent || 30) / 4);

          if (isSpoken) {
            fill = style.active_color || '#D4FF3F';
            ctx.shadowColor = style.active_color || '#D4FF3F';
            shadowBlurVal = Math.round(10 + glowBonus);
          } else if (isHighlight) {
            fill = style.keyword_color || '#FFDF00';
            ctx.shadowColor = style.keyword_color || '#FFDF00';
            shadowBlurVal = 6;
          } else {
            ctx.shadowColor = 'rgba(0,0,0,0.85)';
          }

          ctx.save();
          if (isSpoken && animType === 'fade') {
            ctx.globalAlpha = Math.min(1.0, 0.4 + progress * 1.5);
          }

          const textX = curX + item.width / 2;
          const drawY = lineY + animOffsetY;

          if (scale !== 1.0 || animOffsetY !== 0) {
            ctx.translate(textX, drawY);
            ctx.scale(scale, scale);
            ctx.translate(-textX, -drawY);
          }

          // Draw shadow & stroke
          ctx.shadowBlur = shadowBlurVal;
          ctx.lineJoin = 'round';
          ctx.miterLimit = 2;
          ctx.strokeStyle = style.outline_color || '#000000';
          ctx.lineWidth = Math.round((style.outline_width || 2) * 4);

          ctx.strokeText(item.displayText, textX, drawY);
          ctx.fillStyle = fill;
          ctx.fillText(item.displayText, textX, drawY);

          ctx.restore();

          curX += item.width;
        }
      });
    } else {
      // Fallback single line text
      const displayText = transformCase(block.text);
      ctx.strokeStyle = style.outline_color || '#000000';
      ctx.lineWidth = 8;
      ctx.strokeText(displayText, w / 2, posY);
      ctx.fillStyle = style.text_color || '#FFFFFF';
      ctx.fillText(displayText, w / 2, posY);
    }
    ctx.restore();
  }

  drawHookBanner(text, hookStyle, w, h) {
    const ctx = this.capCtx;
    ctx.save();
    ctx.font = '800 36px "Montserrat", sans-serif';
    ctx.textAlign = 'center';
    const textW = ctx.measureText(text).width + 48;
    const bgY = 80;

    // Background pill
    ctx.fillStyle = hookStyle === 'lime' ? '#D4FF3F' : '#FFFFFF';
    ctx.beginPath();
    ctx.roundRect((w - textW) / 2, bgY - 28, textW, 56, 12);
    ctx.fill();

    // Text
    ctx.fillStyle = '#0F1015';
    ctx.fillText(text, w / 2, bgY + 10);
    ctx.restore();
  }
}
