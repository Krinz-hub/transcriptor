/**
 * Sounds Panel Controller.
 * Spec Reference: Section 2.3 Panel 4 (Sounds & CC0 Effects).
 * Loads /sfx/lib.json, filters categories, previews audio, adds sound to timeline.
 */

import { store } from '../store.js';
import { showToast } from './captions.js';

export class SoundsPanel {
  constructor() {
    this.listEl = document.getElementById('sfxList');
    this.searchEl = document.getElementById('sfxSearch');
    this.catChips = document.getElementById('sfxCatChips');
    this.audioPreview = new Audio();
    this.catalog = [];
    this.activeCat = 'all';

    this.initEvents();
    this.loadCatalog();
  }

  async loadCatalog() {
    try {
      const res = await fetch('/sfx/lib.json');
      if (res.ok) {
        this.catalog = await res.json();
        this.render();
      }
    } catch (err) {
      console.error('Failed to load sfx library:', err);
    }
  }

  initEvents() {
    this.searchEl.addEventListener('input', () => this.render());

    this.catChips.addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (!chip) return;
      this.catChips.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      this.activeCat = chip.dataset.cat;
      this.render();
    });
  }

  render() {
    this.listEl.innerHTML = '';
    const q = this.searchEl.value.toLowerCase().trim();

    const filtered = this.catalog.filter(item => {
      const matchCat = this.activeCat === 'all' || item.cat === this.activeCat;
      const matchQ = !q || item.name.toLowerCase().includes(q) || item.tags.toLowerCase().includes(q);
      return matchCat && matchQ;
    });

    filtered.forEach(item => {
      const row = document.createElement('div');
      row.style.background = 'var(--bg-input)';
      row.style.border = '1px solid var(--border-color)';
      row.style.borderRadius = 'var(--radius-md)';
      row.style.padding = '8px 10px';
      row.style.display = 'flex';
      row.style.alignItems = 'center';
      row.style.justifyContent = 'space-between';

      const info = document.createElement('div');
      info.style.display = 'flex';
      info.style.alignItems = 'center';
      info.style.gap = '8px';

      const playBtn = document.createElement('button');
      playBtn.className = 'btn btn-ghost';
      playBtn.style.padding = '2px 6px';
      playBtn.textContent = '▶';
      playBtn.addEventListener('click', () => {
        this.audioPreview.src = `/sfx/${item.file}`;
        this.audioPreview.play();
      });

      const title = document.createElement('span');
      title.style.fontSize = '12px';
      title.textContent = item.name;

      info.appendChild(playBtn);
      info.appendChild(title);

      const addBtn = document.createElement('button');
      addBtn.className = 'btn btn-primary';
      addBtn.style.padding = '2px 8px';
      addBtn.style.fontSize = '12px';
      addBtn.textContent = '+ Add';
      addBtn.addEventListener('click', () => {
        if (!store.currentProject) return;
        store.pushUndo();
        if (!store.currentProject.sfx_track) store.currentProject.sfx_track = [];
        
        store.currentProject.sfx_track.push({
          id: `sfx_${Date.now()}`,
          sfx_id: item.id,
          name: item.name,
          file: item.file,
          time: round(store.activeTime, 2),
          duration: item.duration || 0.4
        });

        store.notify('project_updated', store.currentProject);
        store.saveProject();
        showToast(`Added sound "${item.name}" at playhead`, 'info');
      });

      row.appendChild(info);
      row.appendChild(addBtn);
      this.listEl.appendChild(row);
    });
  }
}

function round(val, dec) {
  return Math.round(val * Math.pow(10, dec)) / Math.pow(10, dec);
}
