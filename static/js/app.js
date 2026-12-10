/**
 * Studio Application Entry Point & Router.
 * Spec Reference: Section 1.3 (Route Map) & Section 9.4 (Shortcuts).
 * Manages hash routing (#project_id), keyboard events, and view lifecycle.
 */

import { store } from './store.js';
import { StudioCanvas } from './canvas.js';
import { StudioTimeline } from './timeline.js';
import { CaptionsPanel, showToast } from './panels/captions.js';
import { TemplatesPanel } from './panels/templates.js';
import { CustomisePanel } from './panels/customise.js';
import { SoundsPanel } from './panels/sounds.js';
import { SettingsPanel } from './panels/settings.js';
import { ExportController } from './export.js';

class StudioApp {
  constructor() {
    this.homeView = document.getElementById('homeView');
    this.editorView = document.getElementById('editorView');
    this.projectListEl = document.getElementById('projectList');
    this.projectsEmptyEl = document.getElementById('projectsEmpty');

    // Ensure upload modal is completely hidden on boot
    const uploadModal = document.getElementById('uploadProgressModal');
    if (uploadModal) {
      uploadModal.style.display = 'none';
      uploadModal.classList.remove('active');
    }

    // Instantiate subsystem controllers
    this.canvas = new StudioCanvas();
    this.timeline = new StudioTimeline();
    this.captionsPanel = new CaptionsPanel();
    this.templatesPanel = new TemplatesPanel();
    this.customisePanel = new CustomisePanel();
    this.soundsPanel = new SoundsPanel();
    this.settingsPanel = new SettingsPanel();
    this.exporter = new ExportController();

    // Global references for 60fps coordination
    window.studioCanvas = this.canvas;
    window.studioTimeline = this.timeline;

    this.initRouting();
    this.initHubEvents();
    this.initEditorEvents();
    this.initKeyboardShortcuts();
    this.initResizers();
  }

  initRouting() {
    this.loadProjectList();

    const handleHash = async () => {
      const hash = window.location.hash.replace('#', '');
      if (hash) {
        try {
          await store.loadProject(hash);
          this.showView('editor');
        } catch (err) {
          console.error('Failed to load project from hash:', err);
          showToast('Project not found, returning to hub', 'error');
          window.location.hash = '';
          this.showView('home');
          this.loadProjectList();
        }
      } else {
        this.showView('home');
        this.loadProjectList();
      }
    };

    window.addEventListener('hashchange', handleHash);
    handleHash();
  }

  showView(viewName) {
    if (viewName === 'editor') {
      this.homeView.classList.remove('active');
      this.editorView.classList.add('active');
      setTimeout(() => {
        if (this.canvas) {
          this.canvas.updateContainerDimensions();
          this.canvas.render();
        }
        if (this.timeline) {
          this.timeline.renderTimeline();
        }
      }, 50);
    } else {
      this.editorView.classList.remove('active');
      this.homeView.classList.add('active');
    }
  }

  initHubEvents() {
    const dropzone = document.getElementById('drop');
    const fileInput = document.getElementById('fileInput');

    dropzone.addEventListener('click', () => fileInput.click());
    document.getElementById('btnNewProjectTop').addEventListener('click', () => fileInput.click());

    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));

    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        this.handleFileUpload(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        this.handleFileUpload(e.target.files[0]);
      }
    });

    // Sample CTA button
    document.getElementById('btnSampleTop').addEventListener('click', async () => {
      showToast('Loading pre-transcribed sample clip...', 'info');
      try {
        const res = await fetch('/api/projects/sample', { method: 'POST' });
        if (!res.ok) {
          const raw = await res.text();
          let msg = `Error (${res.status})`;
          try { msg = JSON.parse(raw).detail || msg; } catch { msg = raw || msg; }
          throw new Error(msg);
        }
        const proj = await res.json();
        window.location.hash = proj.id;
        await store.loadProject(proj.id);
        this.showView('editor');
      } catch (err) {
        showToast('Failed to load sample clip: ' + err.message, 'error');
      }
    });
  }

  async handleFileUpload(file) {
    const modal = document.getElementById('uploadProgressModal');
    const statusTitle = document.getElementById('uploadStatusTitle');
    const statusDesc = document.getElementById('uploadStatusDesc');
    const progressFill = document.getElementById('uploadProgressFill');
    const stepsEl = document.getElementById('uploadStatusSteps');

    const mapStepBucket = (key) => {
      if (key === 'uploading' || key === 'saving' || key === 'metadata') return 'uploading';
      if (key === 'proxy') return 'proxy';
      if (key === 'audio') return 'audio';
      if (key === 'asr') return 'asr';
      return 'validate';
    };

    const setModalProgress = (stepKey, title, desc, pct) => {
      if (statusTitle && title) statusTitle.textContent = title;
      if (statusDesc && desc) statusDesc.textContent = desc;
      if (progressFill && typeof pct === 'number' && !Number.isNaN(pct)) {
        progressFill.style.width = `${Math.max(0, Math.min(100, pct))}%`;
      }
      if (stepsEl) {
        const bucketOrder = ['uploading', 'proxy', 'audio', 'asr', 'validate'];
        const activeBucket = stepKey === 'done' ? 'done' : mapStepBucket(stepKey || 'uploading');
        const activeIdx = activeBucket === 'done' ? bucketOrder.length : bucketOrder.indexOf(activeBucket);
        stepsEl.querySelectorAll('[data-step]').forEach((row) => {
          const idx = bucketOrder.indexOf(row.dataset.step);
          const baseLabel = row.dataset.baseLabel || row.textContent.replace(/^[✓▶○]\s*/, '');
          row.dataset.baseLabel = baseLabel;
          if (idx < activeIdx) {
            row.textContent = `✓ ${baseLabel}`;
            row.style.color = '#86efac';
            row.style.fontWeight = '600';
          } else if (idx === activeIdx) {
            row.textContent = `▶ ${baseLabel}`;
            row.style.color = 'var(--accent, #D4FF3F)';
            row.style.fontWeight = '700';
          } else {
            row.textContent = `○ ${baseLabel}`;
            row.style.color = 'var(--text-muted)';
            row.style.fontWeight = '400';
          }
        });
      }
    };

    const jobId = (window.crypto && crypto.randomUUID)
      ? crypto.randomUUID()
      : `job_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

    if (modal) {
      modal.style.display = 'flex';
      modal.classList.add('active');
      const sizeMb = (file.size / (1024 * 1024)).toFixed(1);
      setModalProgress('uploading', 'Uploading Media...', `Sending "${file.name}" (${sizeMb} MB) to local server...`, 2);
    }

    const hubSelect = document.getElementById('hubModelSelect');
    const asrSelect = document.getElementById('asrModelSelect');
    const chosenModel = (hubSelect && hubSelect.value) || (asrSelect && asrSelect.value) || 'mobiuslabsgmbh/faster-whisper-large-v3-turbo';

    const hubLang = document.getElementById('hubLangSelect');
    const chosenLang = (hubLang && hubLang.value) || 'hinglish';

    const fd = new FormData();
    fd.append('file', file);
    fd.append('model_name', chosenModel);
    fd.append('language', chosenLang);
    fd.append('script_mode', chosenLang === 'english' ? 'latin' : 'roman');
    fd.append('job_id', jobId);

    let pollTimer = null;
    const stopPolling = () => {
      if (pollTimer) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
    };

    const startPolling = () => {
      if (pollTimer) return;
      pollTimer = setInterval(async () => {
        try {
          const r = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
          if (!r.ok) return;
          const job = await r.json();
          if (job && job.step_key && job.step_key !== 'uploading') {
            setModalProgress(job.step_key, job.title, job.detail, job.percent);
          }
        } catch {}
      }, 250);
    };

    try {
      const proj = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/api/projects/upload');

        xhr.upload.onprogress = (ev) => {
          if (ev.lengthComputable && ev.total > 0) {
            const upPct = (ev.loaded / ev.total) * 100;
            const loadedMb = (ev.loaded / (1024 * 1024)).toFixed(1);
            const totalMb = (ev.total / (1024 * 1024)).toFixed(1);
            if (upPct < 100) {
              setModalProgress(
                'uploading',
                `Uploading "${file.name}"...`,
                `${Math.round(upPct)}% uploaded (${loadedMb} MB / ${totalMb} MB)`,
                upPct * 0.05
              );
            } else {
              setModalProgress('saving', 'Processing on Server...', 'Upload received. Starting media inspection...', 5);
              startPolling();
            }
          }
        };

        xhr.upload.onload = () => {
          setModalProgress('saving', 'Processing on Server...', 'Upload complete. Starting pipeline...', 5);
          startPolling();
        };

        xhr.onload = () => {
          stopPolling();
          if (xhr.status >= 200 && xhr.status < 300) {
            try {
              resolve(JSON.parse(xhr.responseText));
            } catch (e) {
              reject(new Error('Invalid server JSON response'));
            }
          } else {
            let errMsg = `Upload failed (${xhr.status})`;
            try {
              const errObj = JSON.parse(xhr.responseText);
              errMsg = errObj.detail || errMsg;
            } catch {
              if (xhr.responseText) errMsg = xhr.responseText;
            }
            reject(new Error(errMsg));
          }
        };

        xhr.onerror = () => {
          stopPolling();
          reject(new Error('Network error while uploading media'));
        };

        xhr.send(fd);
      });

      setModalProgress('done', 'Project Ready!', 'Opening Studio Editor...', 100);
      window.location.hash = proj.id;
      await store.loadProject(proj.id);
      this.showView('editor');

      if (modal) {
        modal.style.display = 'none';
        modal.classList.remove('active');
      }
      showToast('Project ready for editing!', 'success');
    } catch (err) {
      stopPolling();
      if (modal) {
        modal.style.display = 'none';
        modal.classList.remove('active');
      }
      showToast('Upload/Transcription failed: ' + err.message, 'error');
    }
  }

  async loadProjectList() {
    try {
      const res = await fetch('/api/projects');
      const projects = await res.json();
      this.projectListEl.innerHTML = '';

      if (projects.length === 0) {
        this.projectsEmptyEl.style.display = 'block';
        return;
      }
      this.projectsEmptyEl.style.display = 'none';

      projects.forEach(p => {
        const row = document.createElement('li');
        row.className = 'project-row';

        const info = document.createElement('div');
        info.className = 'project-info';
        info.innerHTML = `
          <div class="project-title">${p.name}</div>
          <div class="project-meta">${p.duration}s · ${p.caption_count} captions · ${p.template_id}</div>
        `;
        info.addEventListener('click', async () => {
          window.location.hash = p.id;
          await store.loadProject(p.id);
          this.showView('editor');
        });

        const delBtn = document.createElement('button');
        delBtn.className = 'btn btn-ghost';
        delBtn.textContent = '🗑';
        delBtn.title = 'Delete project';
        delBtn.addEventListener('click', async (e) => {
          e.stopPropagation();
          if (confirm(`Delete project "${p.name}"?`)) {
            await fetch(`/api/projects/${p.id}`, { method: 'DELETE' });
            this.loadProjectList();
            showToast('Project deleted', 'info');
          }
        });

        row.appendChild(info);
        row.appendChild(delBtn);
        this.projectListEl.appendChild(row);
      });
    } catch (err) {
      console.error('Failed to list projects:', err);
    }
  }

  initEditorEvents() {
    // Back to projects button
    document.getElementById('barProject').addEventListener('click', () => {
      window.location.hash = '';
    });

    // Rename project
    const nameInput = document.getElementById('projectName');
    nameInput.addEventListener('change', () => {
      if (store.currentProject) {
        store.currentProject.name = nameInput.value.trim() || 'Untitled Project';
        store.saveProject();
      }
    });

    store.subscribe((event, data) => {
      if (event === 'project_loaded') {
        nameInput.value = data.name;
      }
    });

    // Left Tool Rail panel switching
    document.getElementById('rail').addEventListener('click', (e) => {
      const btn = e.target.closest('.rail-btn');
      if (!btn) return;
      const targetPanel = btn.dataset.p;

      document.querySelectorAll('#rail .rail-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      document.querySelectorAll('#panelDrawer .panel-content').forEach(p => p.classList.remove('active'));
      const activeEl = document.getElementById(`panel${targetPanel.charAt(0).toUpperCase() + targetPanel.slice(1)}`);
      if (activeEl) activeEl.classList.add('active');
    });

    // Shortcuts dialog
    const keysDialog = document.getElementById('keysDialog');
    document.getElementById('btnShortcuts').addEventListener('click', () => keysDialog.showModal());
    document.getElementById('btnCloseKeys').addEventListener('click', () => keysDialog.close());

    // Help popover
    document.getElementById('btnHelp').addEventListener('click', () => {
      alert("Studio Local Clean-Room Clone:\n- Offline Whisper Hinglish captions\n- Multi-layer canvas editor\n- 100% unlocked export (MP4, MOV, SRT, VTT, TXT)");
    });
  }

  initKeyboardShortcuts() {
    window.addEventListener('keydown', (e) => {
      // Ignore if typing in text inputs or editable areas
      if (['INPUT', 'TEXTAREA'].includes(e.target.tagName) || e.target.isContentEditable) return;

      if (e.code === 'Space') {
        e.preventDefault();
        this.timeline.togglePlay();
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        const step = e.shiftKey ? 5.0 : 1.0;
        const newTime = Math.max(0, store.activeTime - step);
        store.setTime(newTime);
        if (this.canvas && this.canvas.video) this.canvas.video.currentTime = newTime;
      } else if (e.code === 'ArrowRight') {
        e.preventDefault();
        const step = e.shiftKey ? 5.0 : 1.0;
        const dur = store.currentProject ? store.currentProject.duration : 14;
        const newTime = Math.min(dur, store.activeTime + step);
        store.setTime(newTime);
        if (this.canvas && this.canvas.video) this.canvas.video.currentTime = newTime;
      } else if (e.key === ',' || e.key === '<') {
        // Jump to previous caption
        this.jumpCaption(-1);
      } else if (e.key === '.' || e.key === '>') {
        // Jump to next caption
        this.jumpCaption(1);
      } else if (e.key === 'm' || e.key === 'M') {
        document.getElementById('btnMute').click();
      } else if (e.shiftKey && (e.key === 's' || e.key === 'S')) {
        // Shift+S: Split caption block at playhead
        e.preventDefault();
        this.timeline.splitAtPlayhead();
      } else if (!e.shiftKey && (e.key === 's' || e.key === 'S')) {
        // S: Split video piece at playhead
        e.preventDefault();
        this.timeline.splitVideoAtPlayhead();
      } else if (e.key === 'n' || e.key === 'N') {
        // N: Add caption at playhead
        e.preventDefault();
        this.captionsPanel.addCaptionAtPlayhead();
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        // Delete selected piece or caption
        this.timeline.deleteSelected();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'c' || e.key === 'C')) {
        // Clipboard Copy
        this.copySelected();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'x' || e.key === 'X')) {
        // Clipboard Cut
        this.cutSelected();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'v' || e.key === 'V')) {
        // Clipboard Paste
        this.pasteClipboard();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'z' || e.key === 'Z')) {
        e.preventDefault();
        if (e.shiftKey) store.redo();
        else store.undo();
        this.timeline.updateUndoRedoButtons();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || e.key === 'Y')) {
        e.preventDefault();
        store.redo();
        this.timeline.updateUndoRedoButtons();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'e' || e.key === 'E')) {
        e.preventDefault();
        document.getElementById('btnExportTop').click();
      } else if ((e.ctrlKey || e.metaKey) && (e.key === 'f' || e.key === 'F')) {
        e.preventDefault();
        this.captionsPanel.toggleFindPanel();
      }
    });

    // Zoom timeline with Ctrl+Wheel
    const tlViewport = document.getElementById('tlViewport');
    if (tlViewport) {
      tlViewport.addEventListener('wheel', (e) => {
        if (e.ctrlKey || e.metaKey) {
          e.preventDefault();
          const delta = e.deltaY < 0 ? 0.2 : -0.2;
          const zoomEl = document.getElementById('tlZoom');
          if (zoomEl) {
            const nextZoom = Math.max(1, Math.min(5, parseFloat(zoomEl.value) + delta));
            zoomEl.value = nextZoom.toFixed(1);
            this.timeline.zoomScale = nextZoom;
            this.timeline.renderTimeline();
          }
        }
      }, { passive: false });
    }
  }

  async copySelected() {
    if (!store.currentProject || !store.selectedBlockId) return;
    const block = (store.currentProject.caption_blocks || []).find(b => b.id === store.selectedBlockId);
    if (!block) return;
    store.clipboardData = JSON.parse(JSON.stringify(block));
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(block.text);
      }
    } catch {}
    showToast(`Copied: "${block.text}"`, 'info');
  }

  async cutSelected() {
    if (!store.currentProject || !store.selectedBlockId) return;
    await this.copySelected();
    this.timeline.deleteSelected();
    showToast('Cut caption', 'info');
  }

  async pasteClipboard() {
    if (!store.currentProject) return;
    let pasteText = '';
    let pasteWords = null;
    let dur = 2.0;

    if (store.clipboardData) {
      pasteText = store.clipboardData.text;
      dur = Math.max(0.5, (store.clipboardData.end - store.clipboardData.start) || 2.0);
      pasteWords = store.clipboardData.words ? JSON.parse(JSON.stringify(store.clipboardData.words)) : null;
    } else {
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          pasteText = await navigator.clipboard.readText();
        }
      } catch {}
    }

    if (!pasteText) return;

    const time = store.activeTime;
    const blocks = store.currentProject.caption_blocks || [];
    const collision = blocks.find(b => time >= b.start && time < b.end);
    if (collision) {
      showToast("Cannot paste: a caption is already on screen here.", "warning");
      return;
    }

    store.pushUndo();
    const newEnd = Math.min(store.currentProject.duration || 100, time + dur);
    const newBlock = {
      id: `cap_${Date.now()}`,
      start: Number(time.toFixed(2)),
      end: Number(newEnd.toFixed(2)),
      text: pasteText,
      words: []
    };

    if (pasteWords && pasteWords.length > 0) {
      const origStart = pasteWords[0].start || 0;
      newBlock.words = pasteWords.map(w => ({
        ...w,
        start: Number((time + (w.start - origStart)).toFixed(2)),
        end: Number((time + (w.end - origStart)).toFixed(2))
      }));
    } else {
      const toks = pasteText.split(/\s+/).filter(Boolean);
      const perW = (newEnd - time) / (toks.length || 1);
      newBlock.words = toks.map((tok, i) => ({
        text: tok,
        start: Number((time + i * perW).toFixed(2)),
        end: Number((time + (i + 1) * perW).toFixed(2)),
        type: 'word'
      }));
    }

    blocks.push(newBlock);
    blocks.sort((a, b) => a.start - b.start);
    store.selectedBlockId = newBlock.id;
    this.timeline.renderTimeline();
    this.timeline.updateUndoRedoButtons();
    store.notify('project_updated', store.currentProject);
    store.saveProject();
    showToast(`Pasted caption at ${time.toFixed(1)}s`, 'success');
  }

  jumpCaption(direction) {
    if (!store.currentProject) return;
    const blocks = store.currentProject.caption_blocks || [];
    if (blocks.length === 0) return;
    const curTime = store.activeTime;

    if (direction < 0) {
      // Prev
      const prev = [...blocks].reverse().find(b => b.start < curTime - 0.2);
      if (prev) {
        store.setTime(prev.start);
        if (this.canvas && this.canvas.video) this.canvas.video.currentTime = prev.start;
      }
    } else {
      // Next
      const next = blocks.find(b => b.start > curTime + 0.2);
      if (next) {
        store.setTime(next.start);
        if (this.canvas && this.canvas.video) this.canvas.video.currentTime = next.start;
      }
    }
  }

  initResizers() {
    // Horizontal Panel Resizer
    const resizerX = document.getElementById('resizerX');
    const panelDrawer = document.getElementById('panelDrawer');
    let isResizingX = false;

    if (resizerX && panelDrawer) {
      resizerX.addEventListener('mousedown', () => {
        isResizingX = true;
        resizerX.classList.add('resizing');
      });

      // Double-click resets panel width to default 380px
      resizerX.addEventListener('dblclick', () => {
        panelDrawer.style.width = '380px';
      });

      window.addEventListener('mousemove', (e) => {
        if (!isResizingX) return;
        const newWidth = Math.max(300, Math.min(520, e.clientX - 68));
        panelDrawer.style.width = `${newWidth}px`;
      });

      window.addEventListener('mouseup', () => {
        isResizingX = false;
        resizerX.classList.remove('resizing');
      });
    }

    // Horizontal Timeline Resizer
    const resizerY = document.getElementById('resizerY');
    const timelineArea = document.querySelector('.timeline-area');
    let isResizingY = false;

    if (resizerY && timelineArea) {
      resizerY.addEventListener('mousedown', () => {
        isResizingY = true;
        resizerY.classList.add('resizing');
      });

      // Double-click resets timeline height to default 195px
      resizerY.addEventListener('dblclick', () => {
        timelineArea.style.height = '195px';
      });

      window.addEventListener('mousemove', (e) => {
        if (!isResizingY) return;
        const newHeight = Math.max(120, Math.min(360, window.innerHeight - e.clientY));
        timelineArea.style.height = `${newHeight}px`;
      });

      window.addEventListener('mouseup', () => {
        isResizingY = false;
        resizerY.classList.remove('resizing');
      });
    }
  }
}

// Bulletproof Bootstrap for ES Modules
function startApp() {
  if (window._studioAppInstance) return;
  window._studioAppInstance = new StudioApp();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startApp);
} else {
  startApp();
}
