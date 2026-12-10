/**
 * Templates Panel Controller.
 * Spec Reference: Section 2.3 Panel 2.
 * Independent clean-room preset library:
 * - Completely custom non-infringing preset names.
 * - Zero tier badges or paywalls (everything 100% unlocked).
 */

import { store } from '../store.js';
import { showToast } from './captions.js';

export const TEMPLATE_LIBRARY = [
  {
    id: 'minimal_punch',
    name: 'Minimal Punch',
    cat: 'clean',
    config: {
      font_family: 'Baloo 2',
      font_size: 100,
      text_case: 'default',
      text_color: '#FFFFFF',
      active_color: '#D4FF3F',
      keyword_color: '#FFDF00',
      outline_width: 2.0,
      outline_color: '#000000',
      shadow_percent: 30,
      position_y: 80,
      animation: 'pop'
    }
  },
  {
    id: 'cyber_lime',
    name: 'Cyber Lime',
    cat: 'bold',
    config: {
      font_family: 'Anton',
      font_size: 110,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#D4FF3F',
      keyword_color: '#00FFFF',
      outline_width: 3.5,
      outline_color: '#000000',
      shadow_percent: 50,
      position_y: 82,
      animation: 'glow_pulse'
    }
  },
  {
    id: 'desi_kalam',
    name: 'Desi Handwritten',
    cat: 'indic',
    config: {
      font_family: 'Kalam',
      font_size: 105,
      text_case: 'default',
      text_color: '#FFF8E7',
      active_color: '#FF9F43',
      keyword_color: '#FECA57',
      outline_width: 2.0,
      outline_color: '#1E272E',
      shadow_percent: 20,
      position_y: 78,
      animation: 'slide_up'
    }
  },
  {
    id: 'hinglish_bold',
    name: 'Hinglish Bold',
    cat: 'indic',
    config: {
      font_family: 'Teko',
      font_size: 125,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#EE5253',
      keyword_color: '#FFDF00',
      outline_width: 3.0,
      outline_color: '#000000',
      shadow_percent: 40,
      position_y: 80,
      animation: 'hormozi'
    }
  },
  {
    id: 'editorial_serif',
    name: 'Editorial Serif',
    cat: 'clean',
    config: {
      font_family: 'Playfair Display',
      font_size: 95,
      text_case: 'default',
      text_color: '#FFFFFF',
      active_color: '#F1C40F',
      keyword_color: '#E67E22',
      outline_width: 1.5,
      outline_color: '#000000',
      shadow_percent: 25,
      position_y: 82,
      animation: 'fade'
    }
  },
  {
    id: 'classic_devanagari',
    name: 'Classic Devanagari',
    cat: 'indic',
    config: {
      font_family: 'Yatra One',
      font_size: 100,
      text_case: 'default',
      text_color: '#FFFFFF',
      active_color: '#1DD1A1',
      keyword_color: '#F368E0',
      outline_width: 2.5,
      outline_color: '#222F3E',
      shadow_percent: 30,
      position_y: 80,
      animation: 'slide_up'
    }
  },
  {
    id: 'sunset_pulse',
    name: 'Sunset Pulse',
    cat: 'creative',
    config: {
      font_family: 'Montserrat',
      font_size: 100,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#FF6B6B',
      keyword_color: '#FFA502',
      outline_width: 2.5,
      outline_color: '#2F3542',
      shadow_percent: 40,
      position_y: 80,
      animation: 'glow_pulse'
    }
  },
  {
    id: 'street_pop',
    name: 'Street Pop',
    cat: 'bold',
    config: {
      font_family: 'Khand',
      font_size: 115,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#00D2D3',
      keyword_color: '#FF9FF3',
      outline_width: 3.0,
      outline_color: '#000000',
      shadow_percent: 60,
      position_y: 78,
      animation: 'pop'
    }
  },
  {
    id: 'kinetic_bounce',
    name: 'Kinetic Bounce',
    cat: 'creative',
    config: {
      font_family: 'Montserrat',
      font_size: 110,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#A8FF00',
      keyword_color: '#FF8800',
      outline_width: 3.0,
      outline_color: '#0F1015',
      shadow_percent: 50,
      position_y: 80,
      animation: 'bounce'
    }
  },
  {
    id: 'neon_flicker',
    name: 'Neon Glow',
    cat: 'bold',
    config: {
      font_family: 'Anton',
      font_size: 112,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#00F0FF',
      keyword_color: '#B5179E',
      outline_width: 3.2,
      outline_color: '#10002B',
      shadow_percent: 60,
      position_y: 82,
      animation: 'neon_glow'
    }
  },
  {
    id: 'hormozi_punch',
    name: 'Hormozi Punch',
    cat: 'bold',
    config: {
      font_family: 'Anton',
      font_size: 120,
      text_case: 'upper',
      text_color: '#FFFFFF',
      active_color: '#FFE600',
      keyword_color: '#2ECC71',
      outline_width: 3.8,
      outline_color: '#000000',
      shadow_percent: 55,
      position_y: 80,
      animation: 'hormozi'
    }
  },
  {
    id: 'editorial_inter_times',
    name: 'Editorial Slide (Inter + Times)',
    cat: 'clean',
    config: {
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
      animation: 'word_slide_in'
    }
  }
];

export class TemplatesPanel {
  constructor() {
    this.grid = document.getElementById('templatesGrid');
    this.activeCat = 'all';
    this.initEvents();
  }

  initEvents() {
    document.getElementById('templateCats').addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (!chip) return;
      document.querySelectorAll('#templateCats .chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      this.activeCat = chip.dataset.cat;
      this.render();
    });

    this.render();
  }

  render() {
    this.grid.innerHTML = '';
    const filtered = this.activeCat === 'all' 
      ? TEMPLATE_LIBRARY 
      : TEMPLATE_LIBRARY.filter(t => t.cat === this.activeCat);

    filtered.forEach(item => {
      const card = document.createElement('div');
      card.className = 'template-card';
      card.style.background = 'var(--bg-input)';
      card.style.border = '1px solid var(--border-color)';
      card.style.borderRadius = 'var(--radius-md)';
      card.style.padding = '12px 10px';
      card.style.cursor = 'pointer';
      card.style.display = 'flex';
      card.style.flexDirection = 'column';
      card.style.alignItems = 'center';
      card.style.gap = '8px';
      card.style.transition = 'all var(--transition-fast)';

      // Preview box
      const preview = document.createElement('div');
      preview.style.height = '64px';
      preview.style.width = '100%';
      preview.style.background = '#000';
      preview.style.borderRadius = 'var(--radius-sm)';
      preview.style.display = 'flex';
      preview.style.alignItems = 'center';
      preview.style.justifyContent = 'center';
      preview.style.fontFamily = `"${item.config.font_family}", sans-serif`;
      preview.style.fontSize = '14px';
      preview.style.fontWeight = '700';
      preview.style.color = item.config.active_color;
      preview.textContent = 'SAMPLE LOOK';

      // Title
      const title = document.createElement('span');
      title.style.fontSize = '12px';
      title.style.fontWeight = '600';
      title.textContent = item.name;

      // Animation indicator pill
      const animBadge = document.createElement('span');
      animBadge.style.fontSize = '10px';
      animBadge.style.color = 'var(--text-muted)';
      animBadge.style.background = 'rgba(255, 255, 255, 0.05)';
      animBadge.style.padding = '2px 6px';
      animBadge.style.borderRadius = '10px';
      const animLabels = {
        pop: '✨ Pop',
        bounce: '💫 Bounce',
        hormozi: '⚡ Hormozi',
        glow_pulse: '🌟 Glow Pulse',
        neon_glow: '⚡ Neon Glow',
        slide_up: '↑ Slide Up',
        fade: '░ Fade'
      };
      animBadge.textContent = animLabels[item.config.animation] || item.config.animation;

      card.appendChild(preview);
      card.appendChild(title);
      card.appendChild(animBadge);

      card.addEventListener('click', () => {
        store.updateStyle({
          ...item.config,
          template_id: item.id
        });
        showToast(`Applied preset: ${item.name} (${animBadge.textContent})`, 'info');
      });

      this.grid.appendChild(card);
    });
  }
}
