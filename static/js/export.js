/**
 * Export Controller.
 * Spec Reference: Section 2.4 (Export Dialog).
 * Unlocked local exports for MP4, transparent MOV, SRT, VTT, and TXT.
 * Zero watermark, zero signup gate, zero external dependencies.
 */

import { store } from './store.js';
import { showToast } from './panels/captions.js';

export class ExportController {
  constructor() {
    this.dialog = document.getElementById('exportDialog');
    this.form = document.getElementById('exportForm');
    this.mp4Opts = document.getElementById('exportMp4Opts');
    this.btnExportTop = document.getElementById('btnExportTop');
    this.btnClose = document.getElementById('btnCloseExport');
    this.btnSubmit = document.getElementById('btnDoExport');

    this.dirInput = document.getElementById('exportDirInput');
    this.nameInput = document.getElementById('exportNameInput');
    this.browserDlCheck = document.getElementById('exportBrowserDownload');
    this.lastExportBanner = document.getElementById('lastExportBanner');
    this.lastExportPath = document.getElementById('lastExportPath');
    this.btnRevealFinder = document.getElementById('btnRevealFinder');
    this.progressBox = document.getElementById('exportProgressBox');
    this.progressTitle = document.getElementById('exportProgressTitle');
    this.progressPct = document.getElementById('exportProgressPct');
    this.progressFill = document.getElementById('exportProgressFill');
    this.progressDetail = document.getElementById('exportProgressDetail');
    this.currentSavedPath = null;

    this.initEvents();
  }

  initEvents() {
    // Restore last used export directory from localStorage
    const savedDir = localStorage.getItem('studio_export_dir') || '~/Downloads';
    if (this.dirInput) this.dirInput.value = savedDir;

    // Preset directory chips
    const chips = document.querySelectorAll('.dir-preset-chip');
    chips.forEach(chip => {
      chip.addEventListener('click', () => {
        const dir = chip.dataset.dir;
        if (this.dirInput) {
          this.dirInput.value = dir;
          localStorage.setItem('studio_export_dir', dir);
        }
        chips.forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
      });
    });

    if (this.dirInput) {
      this.dirInput.addEventListener('change', () => {
        localStorage.setItem('studio_export_dir', this.dirInput.value.trim());
      });
    }

    if (this.btnRevealFinder) {
      this.btnRevealFinder.addEventListener('click', async () => {
        if (!this.currentSavedPath) return;
        try {
          const res = await fetch('/api/reveal', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: this.currentSavedPath })
          });
          if (res.ok) {
            showToast('Opened in Finder / Explorer', 'info');
          } else {
            const err = await res.json();
            showToast(err.detail || 'Could not open folder', 'error');
          }
        } catch (e) {
          showToast('Could not open folder: ' + e.message, 'error');
        }
      });
    }

    this.btnExportTop.addEventListener('click', () => {
      if (!store.currentProject) return;
      if (this.nameInput && !this.nameInput.value) {
        this.nameInput.placeholder = store.currentProject.name || 'project_export';
      }
      if (this.progressBox) this.progressBox.style.display = 'none';
      this.dialog.showModal();
    });

    this.btnClose.addEventListener('click', () => {
      this.dialog.close();
    });

    // Toggle MP4 specific options
    this.form.querySelectorAll('input[name="fmt"]').forEach(radio => {
      radio.addEventListener('change', (e) => {
        this.mp4Opts.style.display = e.target.value === 'mp4' ? 'flex' : 'none';
      });
    });

    this.form.addEventListener('submit', async (e) => {
      e.preventDefault();
      await this.runExport();
    });
  }

  async runExport() {
    if (!store.currentProject) return;
    const fmt = this.form.querySelector('input[name="fmt"]:checked').value;
    const res = document.getElementById('exportRes').value;
    const quality = document.getElementById('exportQuality').value;
    const customDir = this.dirInput ? this.dirInput.value.trim() : '~/Downloads';
    const customFilename = this.nameInput ? this.nameInput.value.trim() : '';

    if (customDir) {
      localStorage.setItem('studio_export_dir', customDir);
    }

    const jobId = (window.crypto && window.crypto.randomUUID)
      ? window.crypto.randomUUID()
      : `exp_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

    const setExportProgress = (title, detail, pct) => {
      if (this.progressBox) this.progressBox.style.display = 'flex';
      if (this.progressTitle && title) this.progressTitle.textContent = title;
      if (this.progressDetail && detail) this.progressDetail.textContent = detail;
      if (typeof pct === 'number' && !Number.isNaN(pct)) {
        const clamped = Math.max(0, Math.min(100, pct));
        const rounded = Math.round(clamped);
        if (this.progressFill) this.progressFill.style.width = `${clamped}%`;
        if (this.progressPct) this.progressPct.textContent = `${rounded}%`;
        if (rounded < 100) {
          this.btnSubmit.textContent = `Rendering ${fmt.toUpperCase()}... ${rounded}%`;
        }
      }
    };

    this.btnSubmit.disabled = true;
    setExportProgress(`Preparing ${fmt.toUpperCase()}...`, 'Initializing local render...', 3);

    let pollTimer = setInterval(async () => {
      try {
        const r = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
        if (!r.ok) return;
        const job = await r.json();
        if (job && job.step_key && job.step_key !== 'uploading') {
          setExportProgress(job.title, job.detail, job.percent);
        }
      } catch {}
    }, 200);

    try {
      const response = await fetch('/api/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: store.currentProject.id,
          fmt,
          resolution: res,
          quality: quality,
          range_on: false,
          custom_dir: customDir,
          custom_filename: customFilename,
          job_id: jobId
        })
      });

      clearInterval(pollTimer);
      pollTimer = null;

      if (!response.ok) {
        let errMsg = `Export failed (${response.status})`;
        try {
          const raw = await response.text();
          try {
            const err = JSON.parse(raw);
            errMsg = err.detail || errMsg;
          } catch {
            errMsg = raw || errMsg;
          }
        } catch {}
        throw new Error(errMsg);
      }

      const savedPath = response.headers.get('x-saved-path') || response.headers.get('X-Saved-Path') || '';
      this.currentSavedPath = savedPath;

      // Update in-dialog reveal banner
      if (savedPath && this.lastExportBanner && this.lastExportPath) {
        this.lastExportPath.textContent = savedPath;
        this.lastExportBanner.style.display = 'flex';
      }

      // Download file directly in browser if checkbox checked
      const shouldBrowserDl = !this.browserDlCheck || this.browserDlCheck.checked;
      const filename = response.headers.get('content-disposition')?.split('filename=')[1]?.replace(/"/g, '') || `export.${fmt}`;

      if (shouldBrowserDl) {
        setExportProgress('Downloading File...', `Saving ${filename}...`, 99);
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
      }

      setExportProgress('Export Complete!', savedPath ? `Saved to ${savedPath}` : `Downloaded ${filename}`, 100);
      this.btnSubmit.textContent = '✓ Export Complete';

      const destMsg = savedPath ? `Saved to ${savedPath}` : `Downloaded ${filename}`;
      showToast(`Export complete: ${destMsg}`, 'success');
      await new Promise(r => setTimeout(r, 450));
      this.dialog.close();
    } catch (err) {
      if (pollTimer) clearInterval(pollTimer);
      setExportProgress('Export Failed', err.message, 0);
      showToast(`Export error: ${err.message}`, 'error');
    } finally {
      this.btnSubmit.disabled = false;
      this.btnSubmit.textContent = 'Download Now';
    }
  }
}
