"""
Local File-Backed Project Storage & Persistence.
Spec Reference: Section 7 (Settings & Persistence) & Section 2.1 (Local Project List).
All data is saved locally on disk under data/projects/. No remote server or auth needed.
"""

import os
import json
import time
import uuid
import shutil
import threading
import copy
from typing import Dict, List, Any, Optional

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data"))
PROJECTS_DIR = os.path.join(DATA_DIR, "projects")
FONTS_DIR = os.path.join(DATA_DIR, "custom_fonts")
STYLES_FILE = os.path.join(DATA_DIR, "custom_styles.json")
GLOBAL_DICT_FILE = os.path.join(DATA_DIR, "global_dictionary.json")

os.makedirs(PROJECTS_DIR, exist_ok=True)
os.makedirs(FONTS_DIR, exist_ok=True)


class ProjectStore:
    def __init__(self, projects_dir: str = PROJECTS_DIR):
        self.projects_dir = projects_dir
        self._lock = threading.RLock()
        self._cache: Dict[str, Dict[str, Any]] = {}
        os.makedirs(self.projects_dir, exist_ok=True)

    def _get_path(self, project_id: str) -> str:
        # Sanitize project_id
        safe_id = "".join([c for c in project_id if c.isalnum() or c in ("-", "_")])
        return os.path.join(self.projects_dir, f"{safe_id}.json")

    def create_project(
        self,
        name: str,
        media_url: str,
        duration: float,
        transcript_data: Optional[Dict[str, Any]] = None,
        project_id: Optional[str] = None
    ) -> Dict[str, Any]:
        p_id = project_id or f"p_{uuid.uuid4().hex[:12]}"
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        caption_blocks = []
        raw_words = []
        if transcript_data:
            caption_blocks = transcript_data.get("caption_blocks", [])
            raw_words = transcript_data.get("words", [])

        project = {
            "id": p_id,
            "name": name or "Untitled Project",
            "media_url": media_url,
            "duration": round(duration, 3),
            "aspect_ratio": "9:16",
            "framing": "fit",
            "safe_zone": True,
            "caption_blocks": caption_blocks,
            "raw_words": raw_words,
            "cuts": [],
            "sfx_track": [],
            "image_overlays": [],
            "style": {
                "template_id": "editorial_inter_times",
                "font_family": "Inter + Times New Roman MT",
                "keyword_font": "Times New Roman MT",
                "font_size": 105,
                "text_case": "default",
                "text_align": "centre",
                "capitalize_keywords": True,
                "strip_punctuation": False,
                "text_color": "#FFFFFF",
                "active_color": "#D4FF3F",
                "keyword_color": "#FFDF00",
                "gradient_enabled": False,
                "grad_a": "#FF5E3A",
                "grad_b": "#FF2A68",
                "gradient_target": "keywords",
                "glow_percent": 0,
                "shadow_percent": 30,
                "outline_width": 2.0,
                "outline_color": "#000000",
                "box_enabled": False,
                "box_color": "#000000B3",
                "letter_spacing": 0,
                "word_spacing": 100,
                "line_height": 110,
                "animation": "word_slide_in",
                "entrance_anim": "word_slide_in",
                "exit_anim": "fade",
                "anim_speed": 100,
                "position_y": 80,
                "position_x": 50,
                "hook_text": "",
                "hook_style": "lime",
                "hook_duration": 3.0,
                "progress_bar": False,
                "progress_color": "#D4FF3F"
            },
            "settings": {
                "model_name": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
                "words_per_line": 4,
                "max_chars": 0,
                "no_fillers": False,
                "cut_pauses": "off",
                "censor_profanity": False,
                "script_mode": "roman",
                "timing_shift_ms": 0
            },
            "dictionary": {},
            "created_at": now,
            "updated_at": now
        }
        self.save_project(p_id, project)
        return project

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            path = self._get_path(project_id)
            if not os.path.exists(path):
                return self._cache.get(project_id)
            
            # Resilient read with quick retry against concurrent file updates
            for attempt in range(4):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        self._cache[project_id] = copy.deepcopy(data)
                        return data
                except (json.JSONDecodeError, OSError):
                    if attempt < 3:
                        time.sleep(0.02)
                    else:
                        cached = self._cache.get(project_id)
                        if cached:
                            return copy.deepcopy(cached)
                        raise

    def save_project(self, project_id: str, data: Dict[str, Any]) -> bool:
        with self._lock:
            path = self._get_path(project_id)
            tmp_path = f"{path}.tmp.{uuid.uuid4().hex[:8]}"
            data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._cache[project_id] = copy.deepcopy(data)
            try:
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, path)
            finally:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
            return True

    def list_projects(self) -> List[Dict[str, Any]]:
        projects = []
        if not os.path.exists(self.projects_dir):
            return []
        for fname in os.listdir(self.projects_dir):
            if fname.endswith(".json"):
                fpath = os.path.join(self.projects_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        projects.append({
                            "id": data.get("id"),
                            "name": data.get("name"),
                            "duration": data.get("duration", 0),
                            "caption_count": len(data.get("caption_blocks", [])),
                            "template_id": data.get("style", {}).get("template_id", "minimal_punch"),
                            "updated_at": data.get("updated_at")
                        })
                except Exception:
                    continue
        # Sort by updated_at descending
        projects.sort(key=lambda p: p.get("updated_at", ""), reverse=True)
        return projects

    def delete_project(self, project_id: str) -> bool:
        with self._lock:
            self._cache.pop(project_id, None)
            path = self._get_path(project_id)
            if os.path.exists(path):
                os.remove(path)
                return True
            return False

    # Custom styles
    @staticmethod
    def list_custom_styles() -> List[Dict[str, Any]]:
        if os.path.exists(STYLES_FILE):
            try:
                with open(STYLES_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    @staticmethod
    def save_custom_style(name: str, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        styles = ProjectStore.list_custom_styles()
        # Remove existing if same name
        styles = [s for s in styles if s.get("name") != name]
        styles.append({"id": f"style_{uuid.uuid4().hex[:8]}", "name": name, "config": config})
        with open(STYLES_FILE, "w", encoding="utf-8") as f:
            json.dump(styles, f, indent=2)
        return styles

    # Persistent spelling dictionary
    def save_spelling(self, project_id: str, find_term: str, replace_term: str) -> Dict[str, str]:
        """Saves custom spelling override to project and global dictionary."""
        p = self.get_project(project_id)
        if p is not None:
            if "dictionary" not in p:
                p["dictionary"] = {}
            p["dictionary"][find_term.lower().strip()] = replace_term.strip()
            self.save_project(project_id, p)

        # Also persist to global dictionary
        g_dict = {}
        if os.path.exists(GLOBAL_DICT_FILE):
            try:
                with open(GLOBAL_DICT_FILE, "r", encoding="utf-8") as f:
                    g_dict = json.load(f)
            except Exception:
                g_dict = {}
        g_dict[find_term.lower().strip()] = replace_term.strip()
        with open(GLOBAL_DICT_FILE, "w", encoding="utf-8") as f:
            json.dump(g_dict, f, indent=2)

        return p["dictionary"] if p else g_dict
