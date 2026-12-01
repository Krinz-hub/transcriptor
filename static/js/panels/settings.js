/**
 * Settings & Hinglish Engine Panel Controller.
 * Spec Reference: Section 2.3 Panel 6.
 * Controls words-per-line, script style (Roman Hinglish vs Native Devanagari),
 * filler removal, pause cutting, profanity mask, and sync timing shift.
 */

import { store } from '../store.js';
import { showToast } from './captions.js';

export class SettingsPanel {
  constructor() {
    this.asrModelSelect = document.getElementById('asrModelSelect');
    this.wplGroup = document.getElementById('wplGroup');
    this.scriptToggle = document.getElementById('scriptToggle');
    this.fillersSwitch = document.getElementById('fillersSwitch');
    this.cutPausesSelect = document.getElementById('cutPausesSelect');
    this.censorSwitch = document.getElementById('censorSwitch');
    this.shiftSlider = document.getElementById('shiftSlider');
    this.shiftVal = document.getElementById('shiftVal');
    this.btnApply = document.getElementById('btnApplySettings');

    this.initEvents();
  }

  initEvents() {
    store.subscribe((event) => {
      if (event === 'project_loaded') {
        this.syncFromStore();
      }
    });

    // Words per line
    this.wplGroup.addEventListener('click', (e) => {
      const btn = e.target.closest('.segmented-btn');
      if (!btn) return;
      this.wplGroup.querySelectorAll('.segmented-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const wpl = parseInt(btn.dataset.wpl);
      store.updateSettings({ words_per_line: wpl });
      store.rechunkCaptions(wpl);
    });

    // Script Toggle
    this.scriptToggle.addEventListener('click', (e) => {
      const btn = e.target.closest('.segmented-btn');
      if (!btn) return;
      this.scriptToggle.querySelectorAll('.segmented-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      store.updateSettings({ script_mode: btn.dataset.script });
    });

    this.fillersSwitch.addEventListener('change', (e) => {
      store.updateSettings({ no_fillers: e.target.checked });
    });

    this.cutPausesSelect.addEventListener('change', (e) => {
      store.updateSettings({ cut_pauses: e.target.value });
    });

    this.censorSwitch.addEventListener('change', (e) => {
      store.updateSettings({ censor_profanity: e.target.checked });
    });

    this.shiftSlider.addEventListener('input', (e) => {
      const v = parseInt(e.target.value);
      this.shiftVal.textContent = `${v} ms`;
      store.updateSettings({ timing_shift_ms: v });
    });

    // Apply & Retranscribe
    this.btnApply.addEventListener('click', async () => {
      if (!store.currentProject) return;
      this.btnApply.disabled = true;
      this.btnApply.textContent = 'Transcribing with Whisper...';
      showToast('Running local Hinglish transcription pipeline...', 'info');

      try {
        const s = store.currentProject.settings || {};
        const chosenModel = this.asrModelSelect ? this.asrModelSelect.value : 'mobiuslabsgmbh/faster-whisper-large-v3-turbo';

        const query = new URLSearchParams({
          model_name: chosenModel,
          script_mode: s.script_mode || 'roman',
          no_fillers: s.no_fillers ? 'true' : 'false',
          censor_profanity: s.censor_profanity ? 'true' : 'false',
          words_per_line: s.words_per_line || 4,
          timing_shift_ms: s.timing_shift_ms || 0
        });

        const res = await fetch(`/api/projects/${store.currentProject.id}/retranscribe?${query.toString()}`, {
          method: 'POST'
        });

        if (!res.ok) throw new Error('Retranscription failed');
        const updated = await res.json();
        store.currentProject = updated;
        store.notify('project_updated', updated);
        showToast('Transcription and styling updated!', 'success');
      } catch (err) {
        showToast('Transcription error: ' + err.message, 'error');
      } finally {
        this.btnApply.disabled = false;
        this.btnApply.textContent = 'Apply & Retranscribe';
      }
    });
  }

  syncFromStore() {
    if (!store.currentProject) return;
    const s = store.currentProject.settings || {};

    if (this.asrModelSelect && s.model_name) {
      this.asrModelSelect.value = s.model_name;
    }

    const wpl = s.words_per_line || 4;
    this.wplGroup.querySelectorAll('.segmented-btn').forEach(b => {
      b.classList.toggle('active', parseInt(b.dataset.wpl) === wpl);
    });

    const script = s.script_mode || 'roman';
    this.scriptToggle.querySelectorAll('.segmented-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.script === script);
    });

    this.fillersSwitch.checked = !!s.no_fillers;
    this.cutPausesSelect.value = s.cut_pauses || 'off';
    this.censorSwitch.checked = !!s.censor_profanity;
    this.shiftSlider.value = s.timing_shift_ms || 0;
    this.shiftVal.textContent = `${s.timing_shift_ms || 0} ms`;
  }
}
