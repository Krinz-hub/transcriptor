/**
 * Studio State Store & Local Persistence Manager.
 * Spec Reference: Section 7 (Settings & Persistence).
 * Fully offline, syncing with local API endpoints and in-memory undo/redo stacks.
 */

class StudioStore {
  constructor() {
    this.currentProject = null;
    this.activeTime = 0.0;
    this.isPlaying = false;
    this.selectedBlockId = null;
    this.selectedWordIndex = null;
    this.activePanel = 'captions';
    this.undoStack = [];
    this.redoStack = [];
    this.listeners = new Set();
  }

  subscribe(callback) {
    this.listeners.add(callback);
    return () => this.listeners.delete(callback);
  }

  notify(event, data) {
    for (const cb of this.listeners) {
      cb(event, data);
    }
  }

  pushUndo() {
    if (!this.currentProject) return;
    const snapshot = JSON.stringify(this.currentProject);
    this.undoStack.push(snapshot);
    if (this.undoStack.length > 50) this.undoStack.shift();
    this.redoStack = [];
  }

  undo() {
    if (this.undoStack.length === 0) return;
    const current = JSON.stringify(this.currentProject);
    this.redoStack.push(current);
    const prev = this.undoStack.pop();
    this.currentProject = JSON.parse(prev);
    this.notify('project_updated', this.currentProject);
  }

  redo() {
    if (this.redoStack.length === 0) return;
    const current = JSON.stringify(this.currentProject);
    this.undoStack.push(current);
    const next = this.redoStack.pop();
    this.currentProject = JSON.parse(next);
    this.notify('project_updated', this.currentProject);
  }

  async loadProject(projectId) {
    const res = await fetch(`/api/projects/${projectId}`);
    if (!res.ok) throw new Error('Project not found');
    this.currentProject = await res.json();
    this.activeTime = 0.0;
    this.isPlaying = false;
    this.selectedBlockId = null;
    this.undoStack = [];
    this.redoStack = [];
    this.notify('project_loaded', this.currentProject);
    return this.currentProject;
  }

  async saveProject() {
    if (!this.currentProject) return;
    try {
      const res = await fetch(`/api/projects/${this.currentProject.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.currentProject)
      });
      if (!res.ok) return;
      const data = await res.json();
      this.notify('project_saved', data);
      return data;
    } catch (e) {
      console.warn('Auto-save network error:', e);
    }
  }

  setTime(time) {
    const clamped = Math.max(0, Math.min(this.currentProject ? this.currentProject.duration : 1000, time));
    this.activeTime = clamped;
    this.notify('time_updated', clamped);
  }

  setPlaying(playing) {
    this.isPlaying = playing;
    this.notify('play_state_changed', playing);
  }

  selectBlock(blockId) {
    this.selectedBlockId = blockId;
    this.notify('block_selected', blockId);
  }

  updateStyle(patch) {
    this.pushUndo();
    if (!this.currentProject.style) this.currentProject.style = {};
    Object.assign(this.currentProject.style, patch);
    this.notify('style_updated', this.currentProject.style);
    this.saveProject();
  }

  updateSettings(patch) {
    this.pushUndo();
    if (!this.currentProject.settings) this.currentProject.settings = {};
    Object.assign(this.currentProject.settings, patch);
    this.notify('settings_updated', this.currentProject.settings);
    this.saveProject();
  }

  setTimingShift(shiftMs) {
    const ms = parseFloat(shiftMs) || 0.0;
    if (!this.currentProject.style) this.currentProject.style = {};
    if (!this.currentProject.settings) this.currentProject.settings = {};
    this.currentProject.style.timing_shift_ms = ms;
    this.currentProject.settings.timing_shift_ms = ms;
    this.notify('style_updated', this.currentProject.style);
    this.saveProject();
  }

  rechunkCaptions(wordsPerBlock) {
    if (!this.currentProject) return;
    const n = Math.max(1, Math.min(10, parseInt(wordsPerBlock) || 3));
    const currentBlocks = this.currentProject.caption_blocks || [];

    // Collect all word tokens with their start/end timings
    let allWords = [];
    if (this.currentProject.raw_words && this.currentProject.raw_words.length > 0) {
      allWords = this.currentProject.raw_words.filter(w => w.type !== 'spacing');
    } else {
      currentBlocks.forEach(b => {
        if (b.words && b.words.length > 0) {
          b.words.forEach(w => allWords.push({ ...w }));
        } else if (b.text) {
          const toks = b.text.split(/\s+/).filter(Boolean);
          const perW = (b.end - b.start) / (toks.length || 1);
          toks.forEach((tok, i) => {
            allWords.push({
              text: tok,
              start: Number((b.start + i * perW).toFixed(2)),
              end: Number((b.start + (i + 1) * perW).toFixed(2)),
              type: 'word'
            });
          });
        }
      });
    }

    if (allWords.length === 0) return;

    this.pushUndo();
    const newBlocks = [];
    let blockIdx = 1;

    for (let i = 0; i < allWords.length; i += n) {
      const chunk = allWords.slice(i, i + n);
      const start = chunk[0].start;
      const end = chunk[chunk.length - 1].end;
      const text = chunk.map(w => w.text).join(' ');

      newBlocks.push({
        id: `cap_${blockIdx++}`,
        start: Number(start.toFixed(2)),
        end: Number(Math.max(start + 0.2, end).toFixed(2)),
        text: text,
        words: chunk
      });
    }

    this.currentProject.caption_blocks = newBlocks;
    if (!this.currentProject.settings) this.currentProject.settings = {};
    this.currentProject.settings.words_per_line = n;
    this.notify('project_updated', this.currentProject);
    this.saveProject();
  }

  async editWord(blockId, wordIdx, newText, replaceAll = false) {
    if (!this.currentProject || !newText) return null;
    const cleanNew = newText.trim();
    if (!cleanNew) return null;

    this.pushUndo();
    const blocks = this.currentProject.caption_blocks || [];
    let oldText = '';
    let updatedCount = 0;

    const targetBlock = blocks.find(b => b.id === blockId);
    if (targetBlock && targetBlock.words && targetBlock.words[wordIdx]) {
      oldText = targetBlock.words[wordIdx].text;
    }

    if (replaceAll && oldText) {
      const lowerOld = oldText.toLowerCase().replace(/[.,!?;:"]/g, '');
      for (const b of blocks) {
        let changed = false;
        if (b.words) {
          for (const w of b.words) {
            const rawW = (w.text || '').toLowerCase().replace(/[.,!?;:"]/g, '');
            if (rawW === lowerOld) {
              const punctMatch = (w.text || '').match(/[.,!?;:"]+$/);
              w.text = cleanNew + (punctMatch ? punctMatch[0] : '');
              changed = true;
              updatedCount++;
            }
          }
          if (changed) {
            b.text = b.words.map(w => w.text).join(' ');
          }
        }
      }

      if (this.currentProject.raw_words) {
        for (const w of this.currentProject.raw_words) {
          const rawW = (w.text || '').toLowerCase().replace(/[.,!?;:"]/g, '');
          if (rawW === lowerOld) {
            w.text = cleanNew;
          }
        }
      }

      try {
        await fetch(`/api/projects/${this.currentProject.id}/spelling`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ find: oldText, replace: cleanNew })
        });
      } catch (e) {
        console.warn('Failed to save to spelling dictionary:', e);
      }
    } else if (targetBlock) {
      if (targetBlock.words && targetBlock.words[wordIdx]) {
        targetBlock.words[wordIdx].text = cleanNew;
      }
      targetBlock.text = (targetBlock.words || []).map(w => w.text).join(' ');
      updatedCount = 1;
    }

    this.notify('caption_updated', targetBlock);
    this.notify('project_updated', this.currentProject);
    await this.saveProject();
    return { oldText, newText: cleanNew, updatedCount };
  }
}

export const store = new StudioStore();
