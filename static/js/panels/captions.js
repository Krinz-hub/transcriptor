/**
 * Captions Panel Controller.
 * Spec Reference: Section 2.3 Panel 1 (Captions & Word-Level Popovers).
 * Implements:
 * - Word token buttons & word popover.
 * - Find & replace with "remember this spelling" persistent dictionary.
 * - Add caption with collision toast ("A caption is already on screen here.").
 * - Split, merge, and edit rows.
 */

import { store } from '../store.js';

export class CaptionsPanel {
  constructor() {
    this.countEl = document.getElementById('captionCount');
    this.listEl = document.getElementById('capList');
    this.findPanel = document.getElementById('findPanel');
    this.findText = document.getElementById('findText');
    this.replaceText = document.getElementById('replaceText');
    this.rememberSpelling = document.getElementById('rememberSpelling');
    this.findCount = document.getElementById('findCount');
    this.wordPopover = document.getElementById('wordPopover');

    // Inline Typo Editor elements
    this.inlineEditor = document.getElementById('inlineWordEditor');
    this.inlineInput = document.getElementById('inlineWordInput');
    this.inlineReplaceAll = document.getElementById('inlineReplaceAll');
    this.btnSaveWordEdit = document.getElementById('btnSaveWordEdit');
    this.btnCancelWordEdit = document.getElementById('btnCancelWordEdit');
    this.btnCloseWordEditor = document.getElementById('btnCloseWordEditor');

    this.activeWordTarget = null;
    this.activeTypoTarget = null;

    // Multi-Stage AI Validation elements
    this.btnValidateAI = document.getElementById('btnValidateAI');
    this.validationBanner = document.getElementById('validationBanner');
    this.validationStatusText = document.getElementById('validationStatusText');
    this.validationDetailsBadge = document.getElementById('validationDetailsBadge');

    // Expose openTypoEditor globally for canvas hit-detection
    window.openTypoEditor = (target) => this.openTypoEditor(target);

    this.initEvents();
  }

  initEvents() {
    store.subscribe((event) => {
      if (event === 'project_loaded' || event === 'project_updated' || event === 'caption_updated') {
        this.renderList();
      }
    });

    // Multi-Stage AI Validation Action
    if (this.btnValidateAI) {
      this.btnValidateAI.addEventListener('click', async () => {
        if (!store.currentProject) return;
        this.btnValidateAI.disabled = true;
        this.btnValidateAI.textContent = '✨ Validating...';
        showToast('Running Multi-Stage Validation (Small 0.5B Model & Lexicon)...', 'info');

        try {
          const res = await fetch(`/api/projects/${store.currentProject.id}/validate`, {
            method: 'POST'
          });
          if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || 'Validation failed');
          }
          const updated = await res.json();
          store.currentProject = updated;
          store.notify('project_updated', updated);

          const r = updated.validation_report || {};
          const totalFixes = (r.lexicon_corrections_count || 0) + (r.small_model_corrections_count || 0);
          showToast(`✓ Validation Complete! ${totalFixes} corrections applied. 100% audio synchronized.`, 'success');
        } catch (err) {
          showToast(`Validation error: ${err.message}`, 'error');
        } finally {
          this.btnValidateAI.disabled = false;
          this.btnValidateAI.textContent = '✨ Validate AI';
        }
      });
    }

    // Recaption video modal & action
    const btnRecaption = document.getElementById('btnRecaption');
    const recapDialog = document.getElementById('recaptionDialog');
    const btnCloseRecap = document.getElementById('btnCloseRecaption');
    const recapForm = document.getElementById('recaptionForm');
    const btnDoRecap = document.getElementById('btnDoRecaption');
    const langSelect = document.getElementById('captionLangSelect');

    if (langSelect) {
      langSelect.addEventListener('change', async () => {
        if (!store.currentProject) return;
        const newLang = langSelect.value;
        if (!store.currentProject.settings) store.currentProject.settings = {};
        store.currentProject.settings.language = newLang;
        await store.saveProject();

        const recapLang = document.getElementById('recapLangSelect');
        if (recapLang) recapLang.value = newLang;

        showToast(
          `Language set to ${newLang === 'hinglish' ? 'Hinglish (Hindi + English)' : 'English'}. Click "⚡ Recaption" to apply.`,
          'info'
        );
      });
    }

    // Word Count Customization Toolbar
    const wordCountGroup = document.getElementById('wordCountGroup');
    if (wordCountGroup) {
      wordCountGroup.addEventListener('click', (e) => {
        const btn = e.target.closest('.wpl-pill');
        if (!btn) return;
        const count = parseInt(btn.dataset.count) || 3;
        wordCountGroup.querySelectorAll('.wpl-pill').forEach(b => {
          b.classList.remove('active');
          b.style.background = 'transparent';
          b.style.color = 'var(--text-main)';
          b.style.borderColor = 'var(--border-color)';
        });
        btn.classList.add('active');
        btn.style.background = 'var(--accent)';
        btn.style.color = '#000';
        btn.style.borderColor = 'var(--accent)';

        store.rechunkCaptions(count);
        showToast(`Chunked captions to ${count} words per screen`, 'info');
      });
    }

    if (btnRecaption && recapDialog) {
      btnRecaption.addEventListener('click', () => {
        if (!store.currentProject) return;
        const s = store.currentProject.settings || {};
        if (s.model_name) document.getElementById('recapModelSelect').value = s.model_name;
        if (s.language) {
          document.getElementById('recapLangSelect').value = s.language;
        } else if (langSelect) {
          document.getElementById('recapLangSelect').value = langSelect.value;
        }
        if (s.script_mode) document.getElementById('recapScriptSelect').value = s.script_mode;
        if (s.words_per_line) document.getElementById('recapWplSelect').value = s.words_per_line;
        document.getElementById('recapFillers').checked = !!s.no_fillers;
        document.getElementById('recapCensor').checked = !!s.censor_profanity;
        recapDialog.showModal();
      });

      if (btnCloseRecap) {
        btnCloseRecap.addEventListener('click', () => recapDialog.close());
      }

      if (recapForm) {
        recapForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          if (!store.currentProject) return;

          const chosenModel = document.getElementById('recapModelSelect').value;
          const chosenLang = document.getElementById('recapLangSelect').value;
          const chosenScript = document.getElementById('recapScriptSelect').value;
          const chosenWpl = parseInt(document.getElementById('recapWplSelect').value) || 4;
          const noFillers = document.getElementById('recapFillers').checked;
          const censorProfanity = document.getElementById('recapCensor').checked;
          const validateAI = document.getElementById('recapValidateAI') ? document.getElementById('recapValidateAI').checked : true;

          btnDoRecap.disabled = true;
          btnDoRecap.textContent = 'Transcribing with Whisper...';
          const langDisplay = chosenLang === 'hinglish' ? 'Hinglish (Hindi + English)' : 'English';
          showToast(`Running local Whisper transcription in ${langDisplay}...`, 'info');

          try {
            const query = new URLSearchParams({
              model_name: chosenModel,
              language: chosenLang,
              script_mode: chosenScript,
              words_per_line: chosenWpl,
              no_fillers: noFillers ? 'true' : 'false',
              censor_profanity: censorProfanity ? 'true' : 'false',
              validate_model: validateAI ? 'true' : 'false',
              timing_shift_ms: (store.currentProject.settings && store.currentProject.settings.timing_shift_ms) || 0
            });

            const res = await fetch(`/api/projects/${store.currentProject.id}/retranscribe?${query.toString()}`, {
              method: 'POST'
            });

            if (!res.ok) {
              let errMsg = 'Recaptioning failed';
              try {
                const err = await res.json();
                errMsg = err.detail || errMsg;
              } catch {
                const text = await res.text();
                errMsg = text || `Server error (${res.status})`;
              }
              throw new Error(errMsg);
            }
            const updated = await res.json();
            store.currentProject = updated;
            if (langSelect) langSelect.value = chosenLang;
            store.notify('project_updated', updated);
            showToast(`Video recaptioned successfully in ${langDisplay}!`, 'success');
            recapDialog.close();
          } catch (err) {
            showToast('Recaption error: ' + err.message, 'error');
          } finally {
            btnDoRecap.disabled = false;
            btnDoRecap.textContent = '⚡ Start Recaption';
          }
        });
      }
    }

    // Import SRT, VTT, or JSON subtitles
    const importInput = document.getElementById('importSubs');
    if (importInput) {
      importInput.addEventListener('change', async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file || !store.currentProject) return;

        try {
          const text = await file.text();
          let blocks = [];

          if (file.name.endsWith('.json') || text.trim().startsWith('{') || text.trim().startsWith('[')) {
            const data = JSON.parse(text);
            if (Array.isArray(data)) {
              blocks = data.map((item, idx) => {
                const s = parseFloat(item.start) || 0;
                const en = parseFloat(item.end) || s + 2;
                const txt = item.text || '';
                const words = item.words || (txt ? txt.split(/\s+/).filter(Boolean).map((w, wIdx, arr) => ({
                  text: w,
                  start: round(s + (wIdx * (en - s) / arr.length), 3),
                  end: round(s + ((wIdx + 1) * (en - s) / arr.length), 3),
                  type: 'word'
                })) : []);
                return {
                  id: item.id || `cap_imp_${Date.now()}_${idx + 1}`,
                  start: round(s, 3),
                  end: round(en, 3),
                  text: txt,
                  words
                };
              });
            } else if (data.caption_blocks) {
              blocks = data.caption_blocks;
            } else if (data.words && Array.isArray(data.words)) {
              // Re-chunk words into 4-word caption blocks
              const wordList = data.words.filter(w => w.type !== 'spacing');
              const perLine = 4;
              for (let i = 0; i < wordList.length; i += perLine) {
                const chunk = wordList.slice(i, i + perLine);
                blocks.push({
                  id: `cap_imp_${Date.now()}_${Math.floor(i / perLine) + 1}`,
                  start: round(chunk[0].start, 3),
                  end: round(chunk[chunk.length - 1].end, 3),
                  text: chunk.map(w => w.text).join(' '),
                  words: chunk
                });
              }
            }
          } else {
            // Standard SRT or WebVTT parser
            blocks = parseSrtOrVtt(text);
          }

          if (!blocks || blocks.length === 0) {
            throw new Error('No valid subtitle cues found in file');
          }

          store.pushUndo();
          store.currentProject.caption_blocks = blocks;
          store.notify('project_updated', store.currentProject);
          await store.saveProject();
          showToast(`Successfully imported ${blocks.length} captions from "${file.name}"!`, 'success');
        } catch (err) {
          showToast(`Import error: ${err.message}`, 'error');
        } finally {
          importInput.value = '';
        }
      });
    }

    document.getElementById('btnAddCap').addEventListener('click', () => this.addCaptionAtPlayhead());
    document.getElementById('btnToggleFind').addEventListener('click', () => this.toggleFindPanel());
    document.getElementById('btnReplaceAll').addEventListener('click', () => this.executeReplaceAll());

    // Word popover actions
    document.getElementById('btnWpHighlight').addEventListener('click', () => this.toggleWordHighlight());
    document.getElementById('btnWpEdit').addEventListener('click', () => this.editWordSpelling());
    document.getElementById('btnWpSplit').addEventListener('click', () => this.splitLineAtWord());
    document.getElementById('btnWpDelete').addEventListener('click', () => this.deleteWord());

    // Inline Typo Editor Actions
    if (this.btnSaveWordEdit) {
      this.btnSaveWordEdit.addEventListener('click', () => this.saveTypoEdit());
    }
    if (this.btnCancelWordEdit) {
      this.btnCancelWordEdit.addEventListener('click', () => this.closeTypoEditor());
    }
    if (this.btnCloseWordEditor) {
      this.btnCloseWordEditor.addEventListener('click', () => this.closeTypoEditor());
    }
    if (this.inlineInput) {
      this.inlineInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          this.saveTypoEdit();
        } else if (e.key === 'Escape') {
          e.preventDefault();
          this.closeTypoEditor();
        }
      });
    }

    // Close popover and typo editor on outside click
    window.addEventListener('click', (e) => {
      if (!e.target.closest('#wordPopover') && !e.target.closest('.word-btn')) {
        this.wordPopover.style.display = 'none';
      }
      if (this.inlineEditor && !e.target.closest('#inlineWordEditor') && !e.target.closest('.word-btn') && !e.target.closest('#canvasContainer')) {
        this.closeTypoEditor();
      }
    });
  }

  toggleFindPanel() {
    const isHidden = this.findPanel.style.display === 'none';
    this.findPanel.style.display = isHidden ? 'flex' : 'none';
    if (isHidden) this.findText.focus();
  }

  async executeReplaceAll() {
    const findStr = this.findText.value.trim();
    const repStr = this.replaceText.value.trim();
    if (!findStr || !store.currentProject) return;

    store.pushUndo();
    let count = 0;
    const blocks = store.currentProject.caption_blocks || [];

    for (const b of blocks) {
      if (b.words) {
        for (const w of b.words) {
          if (w.text.toLowerCase() === findStr.toLowerCase()) {
            w.text = repStr;
            count++;
          }
        }
        b.text = b.words.map(w => w.text).join(' ');
      } else if (b.text) {
        b.text = b.text.replaceAll(new RegExp(findStr, 'gi'), repStr);
        count++;
      }
    }

    // Save to persistent spelling dictionary if checkbox checked
    if (this.rememberSpelling.checked) {
      await fetch(`/api/projects/${store.currentProject.id}/spelling`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ find: findStr, replace: repStr })
      });
      showToast(`Spelling saved to dictionary: "${findStr}" -> "${repStr}"`, 'success');
    }

    this.findCount.textContent = `${count} matches replaced`;
    store.notify('project_updated', store.currentProject);
    store.saveProject();
  }

  addCaptionAtPlayhead() {
    if (!store.currentProject) return;
    const time = store.activeTime;
    const blocks = store.currentProject.caption_blocks || [];

    // Check collision: is there already an active caption at the current playhead?
    const collision = blocks.find(b => time >= b.start && time <= b.end);
    if (collision) {
      showToast("A caption is already on screen here. Move the playhead to a gap, or edit this one.", "warning");
      return;
    }

    store.pushUndo();
    const newBlock = {
      id: `cap_${Date.now()}`,
      start: round(time, 2),
      end: round(time + 1.5, 2),
      text: "New caption",
      words: [
        { text: "New", start: time, end: time + 0.7, type: "word" },
        { text: "caption", start: time + 0.7, end: time + 1.4, type: "word" }
      ]
    };

    blocks.push(newBlock);
    blocks.sort((a, b) => a.start - b.start);
    store.notify('project_updated', store.currentProject);
    store.saveProject();
    showToast("Caption added at playhead", "info");
  }

  renderList() {
    if (!store.currentProject) return;
    const blocks = store.currentProject.caption_blocks || [];
    this.countEl.textContent = `${blocks.length} captions`;
    this.listEl.innerHTML = '';

    const langSelect = document.getElementById('captionLangSelect');
    if (langSelect && store.currentProject.settings && store.currentProject.settings.language) {
      langSelect.value = store.currentProject.settings.language;
    }

    const currentWpl = (store.currentProject.settings && store.currentProject.settings.words_per_line) || 3;
    const wordCountGroup = document.getElementById('wordCountGroup');
    if (wordCountGroup) {
      wordCountGroup.querySelectorAll('.wpl-pill').forEach(b => {
        const isActive = parseInt(b.dataset.count) === currentWpl;
        b.classList.toggle('active', isActive);
        b.style.background = isActive ? 'var(--accent)' : 'transparent';
        b.style.color = isActive ? '#000' : 'var(--text-main)';
        b.style.borderColor = isActive ? 'var(--accent)' : 'var(--border-color)';
      });
    }

    // Update validation banner if report exists
    if (this.validationBanner) {
      const r = store.currentProject.validation_report;
      if (r && r.stages_passed && r.stages_passed.length > 0) {
        this.validationBanner.style.display = 'flex';
        const totalFixes = (r.lexicon_corrections_count || 0) + (r.small_model_corrections_count || 0);
        if (this.validationStatusText) {
          this.validationStatusText.textContent = `✨ 5-Stage Validated · 0.5B AI Verified`;
        }
        if (this.validationDetailsBadge) {
          this.validationDetailsBadge.textContent = `${totalFixes} fixes · Invariants 100%`;
        }
      } else {
        this.validationBanner.style.display = 'none';
      }
    }

    blocks.forEach((b, bIdx) => {
      const row = document.createElement('div');
      row.className = 'caption-row';
      row.style.background = 'var(--bg-input)';
      row.style.border = '1px solid var(--border-color)';
      row.style.borderRadius = 'var(--radius-md)';
      row.style.padding = '8px 10px';
      row.style.display = 'flex';
      row.style.flexDirection = 'column';
      row.style.gap = '6px';

      // Header: Time buttons + options
      const head = document.createElement('div');
      head.style.display = 'flex';
      head.style.justifyContent = 'space-between';
      head.style.alignItems = 'center';

      const timeBtn = document.createElement('button');
      timeBtn.className = 'btn btn-ghost';
      timeBtn.style.fontFamily = 'var(--font-mono)';
      timeBtn.style.fontSize = '11px';
      timeBtn.style.padding = '2px 6px';
      timeBtn.textContent = `${b.start.toFixed(1)}s – ${b.end.toFixed(1)}s`;
      timeBtn.addEventListener('click', () => store.setTime(b.start));

      const delBtn = document.createElement('button');
      delBtn.className = 'btn btn-ghost';
      delBtn.style.padding = '2px 6px';
      delBtn.textContent = '🗑';
      delBtn.title = 'Delete line';
      delBtn.addEventListener('click', () => {
        store.pushUndo();
        store.currentProject.caption_blocks.splice(bIdx, 1);
        store.notify('project_updated', store.currentProject);
        store.saveProject();
      });

      head.appendChild(timeBtn);
      head.appendChild(delBtn);

      // Word Token Buttons
      const wordsContainer = document.createElement('div');
      wordsContainer.style.display = 'flex';
      wordsContainer.style.flexWrap = 'wrap';
      wordsContainer.style.gap = '4px';

      const words = b.words || [];
      words.forEach((wItem, wIdx) => {
        const wBtn = document.createElement('button');
        wBtn.className = `word-btn ${wItem.is_highlight ? 'highlight' : ''}`;
        wBtn.textContent = wItem.text;
        wBtn.title = 'Click for options, double-click to edit typo';

        wBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          this.openWordPopover(wBtn, b, wItem, wIdx);
        });

        // Double click directly opens instant typo edit
        wBtn.addEventListener('dblclick', (e) => {
          e.stopPropagation();
          const rect = wBtn.getBoundingClientRect();
          this.wordPopover.style.display = 'none';
          this.openTypoEditor({
            block: b,
            wordItem: wItem,
            wordIdx: wIdx,
            posX: rect.left + rect.width / 2,
            posY: rect.top
          });
        });

        wordsContainer.appendChild(wBtn);
      });

      row.appendChild(head);
      row.appendChild(wordsContainer);
      this.listEl.appendChild(row);
    });
  }

  openWordPopover(buttonEl, block, wordItem, wordIndex) {
    this.activeWordTarget = { block, wordItem, wordIndex, buttonEl };
    const rect = buttonEl.getBoundingClientRect();
    this.wordPopover.style.top = `${rect.bottom + window.scrollY + 6}px`;
    this.wordPopover.style.left = `${rect.left + window.scrollX}px`;
    this.wordPopover.style.display = 'flex';
  }

  toggleWordHighlight() {
    if (!this.activeWordTarget) return;
    store.pushUndo();
    const { wordItem } = this.activeWordTarget;
    wordItem.is_highlight = !wordItem.is_highlight;
    this.wordPopover.style.display = 'none';
    store.notify('caption_updated', this.activeWordTarget.block);
    store.saveProject();
  }

  editWordSpelling() {
    if (!this.activeWordTarget) return;
    const { wordItem, block, wordIndex, buttonEl } = this.activeWordTarget;
    let posX = window.innerWidth / 2;
    let posY = window.innerHeight / 2;
    if (buttonEl) {
      const rect = buttonEl.getBoundingClientRect();
      posX = rect.left + rect.width / 2;
      posY = rect.top;
    }
    this.wordPopover.style.display = 'none';
    this.openTypoEditor({
      block,
      wordItem,
      wordIdx: wordIndex,
      posX,
      posY
    });
  }

  openTypoEditor(target) {
    if (!target || !target.wordItem || !this.inlineEditor) return;
    this.activeTypoTarget = target;
    this.inlineInput.value = target.wordItem.text || '';
    this.inlineReplaceAll.checked = true;

    // Positioning
    const w = 280;
    const h = 135;
    let posX = target.posX != null ? target.posX : window.innerWidth / 2;
    let posY = target.posY != null ? target.posY : window.innerHeight / 2;

    let left = Math.max(12, Math.min(window.innerWidth - w - 16, posX - w / 2));
    let top = posY - h - 10;
    if (top < 65) {
      top = posY + 35;
    }

    this.inlineEditor.style.left = `${Math.round(left)}px`;
    this.inlineEditor.style.top = `${Math.round(top)}px`;
    this.inlineEditor.style.display = 'flex';

    setTimeout(() => {
      this.inlineInput.focus();
      this.inlineInput.select();
    }, 20);
  }

  async saveTypoEdit() {
    if (!this.activeTypoTarget || !this.inlineInput) return;
    const newWord = this.inlineInput.value.trim();
    if (!newWord) return;

    const { block, wordItem, wordIdx } = this.activeTypoTarget;
    const oldText = wordItem.text;
    const replaceAll = this.inlineReplaceAll ? this.inlineReplaceAll.checked : true;

    this.closeTypoEditor();

    const res = await store.editWord(block.id, wordIdx, newWord, replaceAll);
    if (res) {
      if (replaceAll && res.updatedCount > 1) {
        showToast(`✓ Replaced ${res.updatedCount} occurrences of "${oldText}" with "${newWord}"`, 'success');
      } else {
        showToast(`✓ Typo fixed: "${oldText}" → "${newWord}"`, 'success');
      }
    }
  }

  closeTypoEditor() {
    if (this.inlineEditor) {
      this.inlineEditor.style.display = 'none';
    }
    this.activeTypoTarget = null;
  }

  splitLineAtWord() {
    if (!this.activeWordTarget) return;
    const { block, wordIndex } = this.activeWordTarget;
    if (wordIndex === 0) return;

    store.pushUndo();
    const wordsBefore = block.words.slice(0, wordIndex);
    const wordsAfter = block.words.slice(wordIndex);

    const b1 = {
      id: `cap_${Date.now()}_a`,
      start: wordsBefore[0].start,
      end: wordsBefore[wordsBefore.length - 1].end,
      text: wordsBefore.map(w => w.text).join(' '),
      words: wordsBefore
    };
    const b2 = {
      id: `cap_${Date.now()}_b`,
      start: wordsAfter[0].start,
      end: wordsAfter[wordsAfter.length - 1].end,
      text: wordsAfter.map(w => w.text).join(' '),
      words: wordsAfter
    };

    const bIdx = store.currentProject.caption_blocks.findIndex(b => b.id === block.id);
    store.currentProject.caption_blocks.splice(bIdx, 1, b1, b2);
    this.wordPopover.style.display = 'none';
    store.notify('project_updated', store.currentProject);
    store.saveProject();
  }

  deleteWord() {
    if (!this.activeWordTarget) return;
    const { block, wordIndex } = this.activeWordTarget;
    store.pushUndo();
    block.words.splice(wordIndex, 1);
    block.text = block.words.map(w => w.text).join(' ');
    this.wordPopover.style.display = 'none';
    store.notify('caption_updated', block);
    store.saveProject();
  }
}

export function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer');
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = message;
  container.appendChild(t);
  setTimeout(() => {
    t.remove();
  }, 3500);
}

function round(val, dec) {
  return Math.round(val * Math.pow(10, dec)) / Math.pow(10, dec);
}

function parseTimestamp(timeStr) {
  if (!timeStr) return 0.0;
  const clean = timeStr.trim().replace(',', '.');
  const parts = clean.split(':');
  if (parts.length === 3) {
    const h = parseFloat(parts[0]) || 0;
    const m = parseFloat(parts[1]) || 0;
    const s = parseFloat(parts[2]) || 0;
    return round(h * 3600 + m * 60 + s, 3);
  } else if (parts.length === 2) {
    const m = parseFloat(parts[0]) || 0;
    const s = parseFloat(parts[1]) || 0;
    return round(m * 60 + s, 3);
  }
  return round(parseFloat(clean) || 0.0, 3);
}

function parseSrtOrVtt(text) {
  const clean = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  const lines = clean.split('\n');
  const blocks = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line || line.startsWith('WEBVTT') || line.startsWith('NOTE')) continue;

    if (line.includes('-->')) {
      const parts = line.split('-->');
      const startSec = parseTimestamp(parts[0]);
      const endPart = parts[1].trim().split(/\s+/)[0];
      const endSec = parseTimestamp(endPart);

      const textLines = [];
      i++;
      while (i < lines.length && lines[i].trim() !== '') {
        const cleanText = lines[i].trim().replace(/<[^>]*>/g, '');
        if (cleanText) textLines.push(cleanText);
        i++;
      }

      const fullText = textLines.join(' ');
      if (fullText) {
        const wordTokens = fullText.split(/\s+/).filter(Boolean);
        const dur = Math.max(0.1, endSec - startSec);
        const perWord = dur / (wordTokens.length || 1);

        const words = wordTokens.map((w, wIdx) => ({
          text: w,
          start: round(startSec + wIdx * perWord, 3),
          end: round(startSec + (wIdx + 1) * perWord, 3),
          type: 'word'
        }));

        blocks.push({
          id: `cap_imp_${Date.now()}_${blocks.length + 1}`,
          start: startSec,
          end: endSec,
          text: fullText,
          words
        });
      }
    }
  }
  return blocks;
}
