/**
 * Customise Panel Controller.
 * Spec Reference: Section 2.3 Panel 3.
 * Manages typography, colors, position, hook text, progress bar, and custom presets.
 */

import { store } from '../store.js';

export class CustomisePanel {
  constructor() {
    this.fontSelect = document.getElementById('fontFamilySelect');
    this.fontSizeSlider = document.getElementById('fontSizeSlider');
    this.fontSizeVal = document.getElementById('fontSizeVal');
    this.caseGroup = document.getElementById('caseGroup');
    this.textColor = document.getElementById('textColor');
    this.activeColor = document.getElementById('activeColor');
    this.keywordColor = document.getElementById('keywordColor');
    this.btnToggleHighlight = document.getElementById('btnToggleHighlight');
    this.posYSlider = document.getElementById('posYSlider');
    this.posYVal = document.getElementById('posYVal');
    this.animSelect = document.getElementById('animSelect');
    this.hookText = document.getElementById('hookText');
    this.progressOn = document.getElementById('progressOn');
    this.custWplGroup = document.getElementById('custWplGroup');
    this.custWplVal = document.getElementById('custWplVal');
    this.syncOffsetSlider = document.getElementById('syncOffsetSlider');
    this.syncOffsetVal = document.getElementById('syncOffsetVal');
    this.btnSyncEarlier = document.getElementById('btnSyncEarlier');
    this.btnSyncReset = document.getElementById('btnSyncReset');
    this.btnSyncLater = document.getElementById('btnSyncLater');

    this.initEvents();
  }

  initEvents() {
    store.subscribe((event, data) => {
      if (event === 'project_loaded' || event === 'style_updated') {
        this.syncFromStore();
      }
    });

    this.fontSelect.addEventListener('change', (e) => {
      store.updateStyle({ font_family: e.target.value });
    });

    this.fontSizeSlider.addEventListener('input', (e) => {
      const val = parseInt(e.target.value);
      this.fontSizeVal.textContent = `${val}%`;
      store.updateStyle({ font_size: val });
    });

    this.caseGroup.addEventListener('click', (e) => {
      const btn = e.target.closest('.segmented-btn');
      if (!btn) return;
      this.caseGroup.querySelectorAll('.segmented-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      store.updateStyle({ text_case: btn.dataset.v });
    });

    this.textColor.addEventListener('input', (e) => {
      store.updateStyle({ text_color: e.target.value });
    });

    this.activeColor.addEventListener('input', (e) => {
      store.updateStyle({ active_color: e.target.value });
    });

    this.keywordColor.addEventListener('input', (e) => {
      store.updateStyle({ keyword_color: e.target.value, disable_highlight: false });
    });

    if (this.btnToggleHighlight) {
      this.btnToggleHighlight.addEventListener('click', () => {
        const curDisabled = Boolean(store.currentProject && store.currentProject.style && store.currentProject.style.disable_highlight);
        store.updateStyle({ disable_highlight: !curDisabled });
      });
    }

    this.posYSlider.addEventListener('input', (e) => {
      const val = parseInt(e.target.value);
      this.posYVal.textContent = `${val}%`;
      store.updateStyle({ position_y: val });
    });

    // Position chips
    document.querySelectorAll('[data-pos]').forEach(chip => {
      chip.addEventListener('click', () => {
        const p = parseInt(chip.dataset.pos);
        this.posYSlider.value = p;
        this.posYVal.textContent = `${p}%`;
        store.updateStyle({ position_y: p });
      });
    });

    if (this.animSelect) {
      this.animSelect.addEventListener('change', (e) => {
        store.updateStyle({ animation: e.target.value });
      });
    }

    this.hookText.addEventListener('input', (e) => {
      store.updateStyle({ hook_text: e.target.value });
    });

    this.progressOn.addEventListener('change', (e) => {
      store.updateStyle({ progress_bar: e.target.checked });
    });

    // Words per line / block chunking
    if (this.custWplGroup) {
      this.custWplGroup.addEventListener('click', (e) => {
        const btn = e.target.closest('.segmented-btn');
        if (!btn) return;
        const count = parseInt(btn.dataset.wpl) || 3;
        this.custWplGroup.querySelectorAll('.segmented-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (this.custWplVal) this.custWplVal.textContent = `${count} words`;
        store.rechunkCaptions(count);
      });
    }

    // Audio Sync Offset
    if (this.syncOffsetSlider) {
      this.syncOffsetSlider.addEventListener('input', (e) => {
        const val = parseInt(e.target.value) || 0;
        if (this.syncOffsetVal) this.syncOffsetVal.textContent = `${val > 0 ? '+' : ''}${val} ms`;
        store.setTimingShift(val);
      });
    }

    if (this.btnSyncEarlier) {
      this.btnSyncEarlier.addEventListener('click', () => {
        const cur = (store.currentProject && store.currentProject.style && store.currentProject.style.timing_shift_ms) || 0;
        const next = Math.max(-300, cur - 50);
        if (this.syncOffsetSlider) this.syncOffsetSlider.value = next;
        if (this.syncOffsetVal) this.syncOffsetVal.textContent = `${next > 0 ? '+' : ''}${next} ms`;
        store.setTimingShift(next);
      });
    }

    if (this.btnSyncLater) {
      this.btnSyncLater.addEventListener('click', () => {
        const cur = (store.currentProject && store.currentProject.style && store.currentProject.style.timing_shift_ms) || 0;
        const next = Math.min(300, cur + 50);
        if (this.syncOffsetSlider) this.syncOffsetSlider.value = next;
        if (this.syncOffsetVal) this.syncOffsetVal.textContent = `${next > 0 ? '+' : ''}${next} ms`;
        store.setTimingShift(next);
      });
    }

    if (this.btnSyncReset) {
      this.btnSyncReset.addEventListener('click', () => {
        if (this.syncOffsetSlider) this.syncOffsetSlider.value = 0;
        if (this.syncOffsetVal) this.syncOffsetVal.textContent = '0 ms';
        store.setTimingShift(0);
      });
    }

    document.getElementById('btnResetStyle').addEventListener('click', () => {
      store.updateStyle({
        font_family: 'Inter + Times New Roman MT',
        font_size: 105,
        text_case: 'default',
        text_color: '#FFFFFF',
        active_color: '#D4FF3F',
        keyword_color: '#FFDF00',
        outline_width: 2.0,
        outline_color: '#0A0A0E',
        shadow_percent: 35,
        position_y: 80,
        animation: 'word_slide_in',
        disable_highlight: false,
        hook_text: '',
        progress_bar: false
      });
    });
  }

  syncFromStore() {
    if (!store.currentProject) return;
    const s = store.currentProject.style || {};
    this.fontSelect.value = s.font_family || 'Baloo 2';
    this.fontSizeSlider.value = s.font_size || 100;
    this.fontSizeVal.textContent = `${s.font_size || 100}%`;
    this.textColor.value = s.text_color || '#FFFFFF';
    this.activeColor.value = s.active_color || '#D4FF3F';
    this.keywordColor.value = s.keyword_color || '#FFDF00';
    if (this.btnToggleHighlight) {
      const disabled = Boolean(s.disable_highlight);
      this.btnToggleHighlight.textContent = disabled ? '✨ Enable Highlight' : '🚫 Remove Highlight';
      this.btnToggleHighlight.style.borderColor = disabled ? 'var(--accent, #D4FF3F)' : 'var(--border-color)';
      this.btnToggleHighlight.style.color = disabled ? 'var(--accent, #D4FF3F)' : '';
    }
    this.posYSlider.value = s.position_y || 80;
    this.posYVal.textContent = `${s.position_y || 80}%`;
    if (this.animSelect) this.animSelect.value = s.animation || 'pop';
    this.hookText.value = s.hook_text || '';
    this.progressOn.checked = !!s.progress_bar;

    const wpl = (store.currentProject.settings && store.currentProject.settings.words_per_line) || 3;
    if (this.custWplVal) this.custWplVal.textContent = `${wpl} words`;
    if (this.custWplGroup) {
      this.custWplGroup.querySelectorAll('.segmented-btn').forEach(b => {
        b.classList.toggle('active', parseInt(b.dataset.wpl) === wpl);
      });
    }

    const shift = Math.round(s.timing_shift_ms || 0);
    if (this.syncOffsetSlider) this.syncOffsetSlider.value = shift;
    if (this.syncOffsetVal) this.syncOffsetVal.textContent = `${shift > 0 ? '+' : ''}${shift} ms`;
  }
}
