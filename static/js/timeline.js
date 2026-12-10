/**
 * Timeline Track Engine & Transport Controller.
 * Spec Reference: Section 2.2 (Bottom Timeline & Transport).
 * Handles:
 * - Playhead scrubbing & time ruler.
 * - Caption blocks with CSS vars (--x, --w), drag-to-move, trim-start, trim-end.
 * - Waveform rendering.
 * - SFX sound pills.
 * - Split (S), Delete, Undo (Ctrl+Z), Redo (Ctrl+Y).
 * - Buttery smooth 60fps playback update loop.
 */

import { store } from './store.js';

export class StudioTimeline {
  constructor() {
    this.viewport = document.getElementById('tlViewport');
    this.tracksContainer = document.getElementById('tlTracks');
    this.ruler = document.getElementById('tlRuler');
    this.blocksContainer = document.getElementById('tlBlocks');
    this.waveformCanvas = document.getElementById('waveformCanvas');
    this.sfxContainer = document.getElementById('tlSfx');
    this.playhead = document.getElementById('playhead');
    this.timeDisplay = document.getElementById('timeDisplay');
    this.playBtn = document.getElementById('btnPlay');
    this.video = document.getElementById('playerVideo');

    this.pxPerSec = 80;
    this.zoomScale = 1.0;
    this.isDraggingPlayhead = false;
    this.activeTrim = null;
    this.activeDrag = null;
    this.draggedBlockId = null;
    this.animFrameId = null;

    this.initEvents();
  }

  initEvents() {
    store.subscribe((event, data) => {
      if (event === 'project_loaded' || event === 'project_updated') {
        this.renderTimeline();
        this.updateUndoRedoButtons();
      } else if (event === 'time_updated') {
        this.updatePlayheadPosition(data);
        this.updateTimeDisplay(data);
      } else if (event === 'play_state_changed') {
        this.playBtn.textContent = data ? '⏸ Pause' : '▶ Play';
        if (data) {
          this.startPlaybackLoop();
        } else {
          this.stopPlaybackLoop();
        }
      }
    });

    // Transport buttons
    if (this.video) {
      this.video.addEventListener('play', () => {
        this.playBtn.textContent = '⏸ Pause';
        if (!store.isPlaying) store.setPlaying(true);
      });
      this.video.addEventListener('pause', () => {
        this.playBtn.textContent = '▶ Play';
        if (store.isPlaying) store.setPlaying(false);
      });
    }
    this.playBtn.addEventListener('click', () => this.togglePlay());
    document.getElementById('btnSplit').addEventListener('click', () => this.splitAtPlayhead());
    document.getElementById('btnDelete').addEventListener('click', () => this.deleteSelected());
    document.getElementById('btnUndo').addEventListener('click', () => {
      store.undo();
      this.updateUndoRedoButtons();
    });
    document.getElementById('btnRedo').addEventListener('click', () => {
      store.redo();
      this.updateUndoRedoButtons();
    });

    const playSpeed = document.getElementById('playSpeed');
    if (playSpeed) {
      playSpeed.addEventListener('change', (e) => {
        if (this.video) this.video.playbackRate = parseFloat(e.target.value);
      });
    }

    const btnMute = document.getElementById('btnMute');
    if (btnMute) {
      btnMute.addEventListener('click', () => {
        if (this.video) {
          this.video.muted = !this.video.muted;
          btnMute.textContent = this.video.muted ? '🔇' : '🔊';
        }
      });
    }

    // Zoom slider
    document.getElementById('tlZoom').addEventListener('input', (e) => {
      this.zoomScale = parseFloat(e.target.value);
      this.renderTimeline();
    });

    // Timeline Scrubbing on Ruler / Track click
    this.viewport.addEventListener('mousedown', (e) => {
      if (e.target.closest('.tl-block') || e.target.closest('.sfx-pill') || e.target.closest('.trim-handle')) return;
      this.isDraggingPlayhead = true;
      this.seekToEvent(e);
    });

    window.addEventListener('mousemove', (e) => {
      if (this.isDraggingPlayhead) {
        this.seekToEvent(e);
      } else if (this.activeTrim) {
        this.handleBlockTrim(e);
      } else if (this.activeDrag) {
        this.handleBlockDrag(e);
      }
    });

    window.addEventListener('mouseup', () => {
      this.isDraggingPlayhead = false;
      if (this.activeTrim) {
        this.activeTrim = null;
        store.saveProject();
      }
      if (this.activeDrag) {
        this.finishBlockDrag();
      }
    });

    // Native Video event hooks
    if (this.video) {
      this.video.addEventListener('play', () => store.setPlaying(true));
      this.video.addEventListener('pause', () => store.setPlaying(false));
      this.video.addEventListener('ended', () => store.setPlaying(false));
    }
  }

  startPlaybackLoop() {
    this.stopPlaybackLoop();
    const useRVFC = Boolean(this.video && typeof this.video.requestVideoFrameCallback === 'function');

    const updateFrame = (mediaTime) => {
      if (!store.isPlaying || !this.video) return;
      const cur = (typeof mediaTime === 'number') ? mediaTime : this.video.currentTime;
      store.activeTime = cur;
      this.updatePlayheadPosition(cur);
      this.updateTimeDisplay(cur);
      if (window.studioCanvas) {
        window.studioCanvas.render();
      }
    };

    if (useRVFC) {
      const onVideoFrame = (_now, metadata) => {
        if (!store.isPlaying || !this.video) return;
        updateFrame(metadata ? metadata.mediaTime : this.video.currentTime);
        this.videoFrameId = this.video.requestVideoFrameCallback(onVideoFrame);
      };
      this.videoFrameId = this.video.requestVideoFrameCallback(onVideoFrame);
    } else {
      const loop = () => {
        if (store.isPlaying && this.video) {
          updateFrame();
          this.animFrameId = requestAnimationFrame(loop);
        }
      };
      this.animFrameId = requestAnimationFrame(loop);
    }
  }

  stopPlaybackLoop() {
    if (this.videoFrameId && this.video && typeof this.video.cancelVideoFrameCallback === 'function') {
      this.video.cancelVideoFrameCallback(this.videoFrameId);
      this.videoFrameId = null;
    }
    if (this.animFrameId) {
      cancelAnimationFrame(this.animFrameId);
      this.animFrameId = null;
    }
  }

  togglePlay() {
    if (!this.video) return;
    if (this.video.paused) {
      this.video.play().catch(e => console.warn('Playback error', e));
      store.setPlaying(true);
    } else {
      this.video.pause();
      store.setPlaying(false);
    }
  }

  seekToEvent(e) {
    const rect = this.tracksContainer.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const dur = store.currentProject ? store.currentProject.duration : 14;
    const time = Math.max(0, Math.min(dur, x / (this.pxPerSec * this.zoomScale)));
    store.setTime(time);
    if (this.video) {
      this.video.currentTime = time;
    }
  }

  updatePlayheadPosition(time) {
    const x = time * this.pxPerSec * this.zoomScale;
    this.playhead.style.left = `${x}px`;
  }

  updateTimeDisplay(time) {
    const dur = store.currentProject ? store.currentProject.duration : 14;
    const fmt = (s) => {
      const m = Math.floor(s / 60);
      const sec = (s % 60).toFixed(1).padStart(4, '0');
      return `${m}:${sec}`;
    };
    this.timeDisplay.textContent = `${fmt(time)} · ${fmt(dur)}`;
  }

  renderTimeline() {
    if (!store.currentProject) return;

    this.updateTimeDisplay(store.activeTime || 0);

    const dur = Math.max(1, store.currentProject.duration || 14);
    const totalW = dur * this.pxPerSec * this.zoomScale;
    this.tracksContainer.style.width = `${Math.max(window.innerWidth, totalW + 100)}px`;

    this.renderRuler(dur);
    this.renderBlocks(dur);
    this.renderWaveform();
    this.renderSfxTrack();
    this.updatePlayheadPosition(store.activeTime);
  }

  renderRuler(duration) {
    this.ruler.innerHTML = '';
    const step = this.zoomScale > 2 ? 0.5 : (this.zoomScale < 0.8 ? 2 : 1);
    for (let t = 0; t <= duration; t += step) {
      const mark = document.createElement('div');
      mark.style.position = 'absolute';
      mark.style.left = `${t * this.pxPerSec * this.zoomScale}px`;
      mark.style.bottom = '2px';
      mark.style.fontSize = '10px';
      mark.style.color = 'var(--text-dim)';
      mark.style.borderLeft = '1px solid var(--border-color)';
      mark.style.paddingLeft = '2px';
      mark.style.height = '12px';
      mark.textContent = `${t}s`;
      this.ruler.appendChild(mark);
    }
  }

  renderBlocks(duration) {
    this.blocksContainer.innerHTML = '';
    const blocks = store.currentProject.caption_blocks || [];

    blocks.forEach((block) => {
      const el = document.createElement('div');
      el.className = `tl-block ${block.id === store.selectedBlockId ? 'selected' : ''}`;
      
      const left = block.start * this.pxPerSec * this.zoomScale;
      const width = Math.max(20, (block.end - block.start) * this.pxPerSec * this.zoomScale);
      
      el.style.left = `${left}px`;
      el.style.width = `${width}px`;
      el.dataset.id = block.id;
      el.textContent = block.text;

      // Trim Handles
      const hLeft = document.createElement('div');
      hLeft.className = 'trim-handle trim-left';
      hLeft.title = 'Trim Start';
      hLeft.addEventListener('mousedown', (e) => {
        e.stopPropagation();
        store.pushUndo();
        this.activeTrim = { type: 'start', block, initialX: e.clientX, initialStart: block.start };
      });

      const hRight = document.createElement('div');
      hRight.className = 'trim-handle trim-right';
      hRight.title = 'Trim End';
      hRight.addEventListener('mousedown', (e) => {
        e.stopPropagation();
        store.pushUndo();
        this.activeTrim = { type: 'end', block, initialX: e.clientX, initialEnd: block.end };
      });

      el.appendChild(hLeft);
      el.appendChild(hRight);

      // Block Drag-to-Move to manually sync audio
      el.addEventListener('mousedown', (e) => {
        if (e.target.closest('.trim-handle')) return;
        this.startBlockDrag(e, block, el);
      });

      // Block selection & seeking
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        if (this.draggedBlockId === block.id) {
          this.draggedBlockId = null;
          return;
        }
        store.selectBlock(block.id);
        store.setTime(block.start);
        if (this.video) {
          this.video.currentTime = block.start;
        }
      });

      this.blocksContainer.appendChild(el);
    });
  }

  startBlockDrag(e, block, el) {
    if (e.button !== 0) return; // Only primary mouse button
    const initialWordOffsets = (block.words || []).map(w => ({
      relStart: w.start - block.start,
      relEnd: w.end - block.start
    }));

    this.activeDrag = {
      block,
      el,
      initialMouseX: e.clientX,
      initialStart: block.start,
      initialEnd: block.end,
      duration: block.end - block.start,
      wordOffsets: initialWordOffsets,
      hasMoved: false,
      badge: null
    };
  }

  handleBlockDrag(e) {
    if (!this.activeDrag) return;
    const { block, el, initialMouseX, initialStart, duration, wordOffsets } = this.activeDrag;
    const deltaX = e.clientX - initialMouseX;

    if (!this.activeDrag.hasMoved) {
      if (Math.abs(deltaX) > 4) {
        this.activeDrag.hasMoved = true;
        this.draggedBlockId = block.id;
        store.pushUndo();
        el.classList.add('dragging');
        store.selectBlock(block.id);

        const badge = document.createElement('div');
        badge.className = 'tl-drag-badge';
        badge.textContent = `${block.start.toFixed(2)}s`;
        el.appendChild(badge);
        this.activeDrag.badge = badge;
      } else {
        return;
      }
    }

    const deltaSec = deltaX / (this.pxPerSec * this.zoomScale);
    const maxDur = (store.currentProject && store.currentProject.duration) || 411.6;

    let newStart = initialStart + deltaSec;
    newStart = Math.max(0, Math.min(maxDur - duration, newStart));

    // Magnetic playhead snap: if within 0.1s of current playhead, snap to it
    if (Math.abs(newStart - store.activeTime) < 0.1) {
      newStart = store.activeTime;
    }

    const newEnd = newStart + duration;

    block.start = round(newStart, 3);
    block.end = round(newEnd, 3);

    // Synchronize child word tokens for karaoke & kinetic animation
    if (block.words && wordOffsets.length === block.words.length) {
      block.words.forEach((w, idx) => {
        const off = wordOffsets[idx];
        w.start = round(newStart + off.relStart, 3);
        w.end = round(newStart + off.relEnd, 3);
      });
    }

    // Live update element position and floating timestamp pill
    const left = newStart * this.pxPerSec * this.zoomScale;
    el.style.left = `${left}px`;
    if (this.activeDrag.badge) {
      this.activeDrag.badge.textContent = `${newStart.toFixed(2)}s - ${newEnd.toFixed(2)}s`;
    }

    // Real-time canvas preview & playhead synchronization
    store.setTime(newStart);
    if (this.video && !store.isPlaying) {
      this.video.currentTime = newStart;
    }
    if (window.studioCanvas) {
      window.studioCanvas.render();
    }
    this.updatePlayheadPosition(newStart);
    this.updateTimeDisplay(newStart);
  }

  finishBlockDrag() {
    if (!this.activeDrag) return;
    const { block, el, hasMoved } = this.activeDrag;

    if (hasMoved) {
      el.classList.remove('dragging');
      if (this.activeDrag.badge) {
        this.activeDrag.badge.remove();
      }

      // Re-sort blocks chronologically
      if (store.currentProject && store.currentProject.caption_blocks) {
        store.currentProject.caption_blocks.sort((a, b) => a.start - b.start);
      }

      this.renderTimeline();
      store.notify('caption_updated', block);
      store.notify('project_updated', store.currentProject);
      store.saveProject();
    }

    this.activeDrag = null;
  }

  handleBlockTrim(e) {
    const { type, block, initialX, initialStart, initialEnd } = this.activeTrim;
    const deltaX = e.clientX - initialX;
    const deltaSec = deltaX / (this.pxPerSec * this.zoomScale);

    if (type === 'start') {
      const newStart = Math.max(0, Math.min(block.end - 0.2, initialStart + deltaSec));
      block.start = round(newStart, 3);
      if (block.words && block.words.length > 0) {
        block.words[0].start = block.start;
        block.words.forEach(w => {
          if (w.start < block.start) w.start = block.start;
          if (w.end < w.start) w.end = round(w.start + 0.05, 3);
        });
      }
    } else if (type === 'end') {
      const newEnd = Math.max(block.start + 0.2, initialEnd + deltaSec);
      block.end = round(newEnd, 3);
      if (block.words && block.words.length > 0) {
        block.words[block.words.length - 1].end = block.end;
        block.words.forEach(w => {
          if (w.end > block.end) w.end = block.end;
          if (w.start > w.end) w.start = round(w.end - 0.05, 3);
        });
      }
    }
    this.renderTimeline();
    store.notify('caption_updated', block);
  }

  renderWaveform() {
    const canvas = this.waveformCanvas;
    const ctx = canvas.getContext('2d');
    canvas.width = this.tracksContainer.offsetWidth;
    canvas.height = 40;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#272b3c';
    ctx.fillRect(0, 19, canvas.width, 2);

    // Draw synthetic amplitude bars matching speech density
    ctx.fillStyle = '#3d4566';
    const bars = Math.floor(canvas.width / 4);
    for (let i = 0; i < bars; i++) {
      const t = (i * 4) / (this.pxPerSec * this.zoomScale);
      const hasSpeech = (store.currentProject.caption_blocks || []).some(b => t >= b.start && t <= b.end);
      const amp = hasSpeech ? 10 + Math.sin(i * 0.4) * 12 : 2;
      ctx.fillRect(i * 4, 20 - amp / 2, 2, amp);
    }
  }

  renderSfxTrack() {
    this.sfxContainer.innerHTML = '';
    const sfxList = store.currentProject.sfx_track || [];

    sfxList.forEach(item => {
      const pill = document.createElement('div');
      pill.className = 'sfx-pill';
      pill.style.left = `${item.time * this.pxPerSec * this.zoomScale}px`;
      pill.innerHTML = `<span>🔊 ${item.name}</span><button class="btn-del-sfx">×</button>`;
      
      pill.querySelector('.btn-del-sfx').addEventListener('click', (e) => {
        e.stopPropagation();
        store.pushUndo();
        store.currentProject.sfx_track = store.currentProject.sfx_track.filter(s => s.id !== item.id);
        this.renderSfxTrack();
        store.saveProject();
      });

      this.sfxContainer.appendChild(pill);
    });
  }

  splitAtPlayhead() {
    if (!store.currentProject) return;
    const time = store.activeTime;
    const blocks = store.currentProject.caption_blocks || [];
    const targetIdx = blocks.findIndex(b => time > b.start && time < b.end);

    if (targetIdx === -1) return;
    store.pushUndo();

    const target = blocks[targetIdx];
    const wordsBefore = (target.words || []).filter(w => w.start < time);
    const wordsAfter = (target.words || []).filter(w => w.start >= time);

    const b1 = {
      id: `cap_${Date.now()}_1`,
      start: target.start,
      end: time,
      text: wordsBefore.map(w => w.text).join(' ') || target.text,
      words: wordsBefore
    };
    const b2 = {
      id: `cap_${Date.now()}_2`,
      start: time,
      end: target.end,
      text: wordsAfter.map(w => w.text).join(' ') || target.text,
      words: wordsAfter
    };

    blocks.splice(targetIdx, 1, b1, b2);
    this.renderTimeline();
    store.notify('project_updated', store.currentProject);
    store.saveProject();
  }

  deleteSelected() {
    if (!store.selectedBlockId || !store.currentProject) return;
    store.pushUndo();
    store.currentProject.caption_blocks = store.currentProject.caption_blocks.filter(b => b.id !== store.selectedBlockId);
    store.selectedBlockId = null;
    this.renderTimeline();
    this.updateUndoRedoButtons();
    store.notify('project_updated', store.currentProject);
    store.saveProject();
  }

  splitVideoAtPlayhead() {
    if (!store.currentProject) return;
    const time = store.activeTime;
    store.pushUndo();
    if (!store.currentProject.cuts) store.currentProject.cuts = [];
    store.currentProject.cuts.push(round(time, 2));
    store.currentProject.cuts.sort((a, b) => a - b);
    this.renderTimeline();
    this.updateUndoRedoButtons();
    store.notify('project_updated', store.currentProject);
    store.saveProject();
    console.log(`Video cut placed at ${time.toFixed(1)}s`);
  }

  updateUndoRedoButtons() {
    const btnUndo = document.getElementById('btnUndo');
    const btnRedo = document.getElementById('btnRedo');
    if (btnUndo) btnUndo.disabled = (store.undoStack.length === 0);
    if (btnRedo) btnRedo.disabled = (store.redoStack.length === 0);
  }
}

function round(val, dec) {
  return Math.round(val * Math.pow(10, dec)) / Math.pow(10, dec);
}
