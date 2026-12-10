"""
Local Studio FastAPI Server.
Spec Reference: Clean-room local offline backend replacing all remote services.
Features:
- 100% offline runtime (no telemetry, no auth/login wall, no billing).
- Local Whisper Large-v3 Turbo ASR with Hinglish accuracy engine.
- Fast web-proxy generation for instantaneous, smooth 60fps video playback.
- Local project persistence on disk.
- FFmpeg MP4 / transparent MOV / SRT / VTT / TXT rendering.
- Serves Vanilla ES module frontend and CC0 assets.
"""

import os
import shutil
import threading
import time
import uuid
import subprocess
from typing import Dict, Any, Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel

from src.asr.transcriber import LocalTranscriber, DEFAULT_ASR_MODEL
from src.asr.audio_utils import get_media_metadata
from src.storage.project_store import ProjectStore, PROJECTS_DIR, FONTS_DIR
from src.export.renderer import LocalRenderer
from src.export.subtitle_writer import generate_srt, generate_vtt, generate_txt

app = FastAPI(title="Local Hinglish Caption Studio")

# Allow local browser requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"}
    )

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": str(exc.detail)}
    )

@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"detail": f"Server processing error: {str(exc)}"}
        )
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css", ".json")):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STATIC_DIR = os.path.join(BASE_DIR, "static")
MEDIA_UPLOAD_DIR = os.path.join(BASE_DIR, "data", "media_uploads")
EXPORTS_DIR = os.path.join(BASE_DIR, "data", "exports")

os.makedirs(MEDIA_UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORTS_DIR, exist_ok=True)

store = ProjectStore()
transcriber = LocalTranscriber(default_model=DEFAULT_ASR_MODEL)

_JOBS_LOCK = threading.Lock()
_JOBS: Dict[str, Dict[str, Any]] = {}


def _set_job(
    job_id: Optional[str],
    step_key: str,
    title: str,
    detail: str,
    percent: Optional[float] = None,
    done: bool = False,
    error: Optional[str] = None
) -> None:
    if not job_id:
        return
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "step_key": step_key,
            "title": title,
            "detail": detail,
            "percent": round(float(percent), 1) if percent is not None else None,
            "done": done,
            "error": error,
            "updated_at": time.time(),
        }


@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
    if not job:
        return {
            "job_id": job_id,
            "step_key": "uploading",
            "title": "Uploading Video...",
            "detail": "Sending media to local server...",
            "percent": None,
            "done": False,
            "error": None,
        }
    return job


# --- System Status & Info ---
@app.get("/api/status")
def get_status():
    return {
        "offline": True,
        "asr_engine": "faster-whisper",
        "models_available": ["large-v3-turbo", "large-v3", "small", "base", "tiny"],
        "default_model": transcriber.default_model,
        "hinglish_engine": "active",
        "export_unlocked": True
    }


# --- Projects CRUD ---
@app.get("/api/projects")
def list_projects():
    return store.list_projects()


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    p = store.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return p


@app.put("/api/projects/{project_id}")
def update_project(project_id: str, data: Dict[str, Any]):
    p = store.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    p.update(data)
    store.save_project(project_id, p)
    return {"ok": True, "updated_at": p.get("updated_at")}


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str):
    ok = store.delete_project(project_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True}


# --- Ingestion & Local Transcription ---
@app.post("/api/projects/sample")
def load_sample_project():
    """Initializes the demo sample project immediately without upload."""
    sample_video = os.path.join(STATIC_DIR, "media", "sample.mp4")
    sample_json = os.path.join(STATIC_DIR, "media", "sample.json")
    
    meta = get_media_metadata(sample_video)
    transcript_data = None
    if os.path.exists(sample_json):
        import json
        with open(sample_json, "r") as f:
            transcript_data = json.load(f)

    project = store.create_project(
        name="Sample clip",
        media_url="/media/sample.mp4",
        duration=meta.get("duration", 14.0),
        transcript_data=transcript_data,
        project_id="sample_clip_demo"
    )
    return project


@app.post("/api/projects/upload")
def upload_media_and_create_project(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    model_name: Optional[str] = Form(DEFAULT_ASR_MODEL),
    language: Optional[str] = Form("hinglish"),
    script_mode: Optional[str] = Form("roman"),
    job_id: Optional[str] = Form(None)
):
    """
    Uploads local video, generates a fast web preview proxy for buttery smooth playback,
    and runs local Whisper Hinglish transcription with live stage progress updates.
    """
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".mp4", ".mov", ".webm", ".mkv", ".avi", ".wav", ".mp3", ".m4a", ".aac"):
        raise HTTPException(status_code=400, detail="Unsupported video/audio format")

    file_id = f"up_{uuid.uuid4().hex[:10]}"
    orig_name = f"{file_id}_orig{ext}"
    orig_path = os.path.join(MEDIA_UPLOAD_DIR, orig_name)

    _set_job(job_id, "saving", "Saving Media...", f"Writing \"{file.filename}\" to local workspace...", 5.0)
    with open(orig_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    _set_job(job_id, "metadata", "Inspecting Media...", f"Probing duration, resolution, and audio streams of \"{file.filename}\"...", 10.0)
    meta = get_media_metadata(orig_path)
    total_dur = float(meta.get("duration", 0.0) or 0.0)

    # Generate ultra-fast web-optimized proxy MP4 for smooth playback in browser
    preview_name = f"{file_id}_preview.mp4"
    preview_path = os.path.join(MEDIA_UPLOAD_DIR, preview_name)
    try:
        try:
            _set_job(job_id, "proxy", "Generating Preview Proxy...", "Transcoding 720p fast-preview proxy with FFmpeg...", 12.0)
            cmd_proxy = [
                "ffmpeg", "-y",
                "-i", orig_path,
                "-vf", "scale=-2:720",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "24",
                "-c:a", "aac",
                "-b:a", "128k",
                "-progress", "pipe:1",
                "-nostats",
                preview_path
            ]
            proc = subprocess.Popen(cmd_proxy, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
            if proc.stdout is not None:
                for line in proc.stdout:
                    line = line.strip()
                    if line.startswith("out_time_ms=") and total_dur > 0:
                        try:
                            out_sec = int(line.split("=", 1)[1]) / 1_000_000.0
                            frac = max(0.0, min(1.0, out_sec / total_dur))
                            _set_job(
                                job_id,
                                "proxy",
                                "Generating Preview Proxy...",
                                f"Encoding 720p preview ({int(round(frac * 100))}% · {out_sec:.1f}s / {total_dur:.1f}s)...",
                                12.0 + frac * 28.0
                            )
                        except Exception:
                            pass
            rc = proc.wait()
            if rc != 0:
                raise subprocess.CalledProcessError(rc, cmd_proxy)
            media_url = f"/uploads/{preview_name}"
        except Exception:
            # Fallback to original
            media_url = f"/uploads/{orig_name}"

        # Transcribe with Whisper + Acoustic Flow + 5-Stage Validator
        lang_hint = "hi" if language in ("hinglish", "hi") else "en"
        effective_script = "latin" if language in ("english", "en") else (script_mode or "roman")

        def on_asr_progress(stage: str, detail: str, sub_pct: Optional[float]):
            mapped_pct = None
            if sub_pct is not None:
                mapped_pct = 40.0 + (float(sub_pct) / 100.0) * 56.0
            step_key = "asr"
            if "Extract" in stage or "Analyz" in stage:
                step_key = "audio"
            elif "Cleanup" in stage or "Validat" in stage or "Timeline" in stage:
                step_key = "validate"
            _set_job(job_id, step_key, f"{stage}...", detail, mapped_pct)

        transcript = transcriber.transcribe_media(
            media_path=orig_path,
            model_name=model_name or DEFAULT_ASR_MODEL,
            language_hint=lang_hint,
            script_mode=effective_script,
            progress_callback=on_asr_progress
        )

        _set_job(job_id, "finalizing", "Finalizing Project...", "Saving project metadata & opening Studio Editor...", 98.0)
        proj_title = name or os.path.splitext(file.filename)[0]

        project = store.create_project(
            name=proj_title,
            media_url=media_url,
            duration=meta.get("duration", 0.0),
            transcript_data=transcript,
            project_id=file_id
        )
        project["original_media_path"] = orig_path
        project["settings"]["model_name"] = model_name or DEFAULT_ASR_MODEL
        project["settings"]["language"] = language or "hinglish"
        project["settings"]["script_mode"] = effective_script
        store.save_project(file_id, project)
        _set_job(job_id, "done", "Project Ready", "Opening Studio Editor...", 100.0, done=True)
        return project
    except Exception as e:
        _set_job(job_id, "error", "Processing Failed", str(e), None, done=True, error=str(e))
        # Clean up orphaned files if upload or transcription fails
        if os.path.exists(orig_path):
            try:
                os.remove(orig_path)
            except OSError:
                pass
        if os.path.exists(preview_path):
            try:
                os.remove(preview_path)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail=f"Upload processing failed: {str(e)}")


# --- Retranscribe with updated settings ---
@app.post("/api/projects/{project_id}/retranscribe")
def retranscribe_project(
    project_id: str,
    model_name: str = DEFAULT_ASR_MODEL,
    language: str = "hinglish",
    script_mode: str = "roman",
    no_fillers: bool = False,
    censor_profanity: bool = False,
    words_per_line: int = 4,
    timing_shift_ms: float = 0.0,
    validate_model: bool = True
):
    p = store.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    # Prefer original media path for best ASR fidelity
    orig_path = p.get("original_media_path")
    if orig_path and os.path.exists(orig_path):
        local_path = orig_path
    else:
        media_url = p.get("media_url", "")
        if media_url.startswith("/uploads/"):
            fname = media_url.replace("/uploads/", "")
            local_path = os.path.join(MEDIA_UPLOAD_DIR, fname)
        elif media_url.startswith("/media/"):
            fname = media_url.replace("/media/", "")
            local_path = os.path.join(STATIC_DIR, "media", fname)
        else:
            raise HTTPException(status_code=400, detail="Media file not found on disk")

    lang_hint = "hi" if language in ("hinglish", "hi") else "en"
    effective_script = "latin" if language in ("english", "en") else (script_mode or "roman")

    user_dict = p.get("spelling_dictionary", {}) or p.get("dictionary", {})
    transcript = transcriber.transcribe_media(
        media_path=local_path,
        model_name=model_name,
        language_hint=lang_hint,
        script_mode=effective_script,
        no_fillers=no_fillers,
        censor_profanity=censor_profanity,
        timing_shift_ms=timing_shift_ms,
        user_dictionary=user_dict,
        words_per_line=words_per_line,
        enable_validation=True,
        use_small_model=validate_model
    )

    p["caption_blocks"] = transcript["caption_blocks"]
    p["raw_words"] = transcript["words"]
    p["validation_report"] = transcript.get("validation_report", {})
    p["settings"]["model_name"] = model_name
    p["settings"]["language"] = language
    p["settings"]["script_mode"] = effective_script
    p["settings"]["no_fillers"] = no_fillers
    p["settings"]["censor_profanity"] = censor_profanity
    p["settings"]["words_per_line"] = words_per_line
    p["settings"]["timing_shift_ms"] = timing_shift_ms
    store.save_project(project_id, p)
    return p


# --- Multi-Stage AI Validation & Verification ---
@app.post("/api/projects/{project_id}/validate")
def validate_project_transcription(
    project_id: str,
    use_small_model: bool = True
):
    """
    Applies the Multi-Stage Validation & Small Model AI Verification pipeline
    directly to project words and caption blocks without needing full re-transcription.
    """
    p = store.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    raw_words = p.get("raw_words", [])
    if not raw_words:
        for b in p.get("caption_blocks", []):
            raw_words.extend(b.get("words", []))

    if not raw_words:
        raise HTTPException(status_code=400, detail="No words found to validate")

    from src.asr.validator import MultiStageValidator
    from src.asr.hinglish_engine import HinglishEngine

    user_dict = p.get("spelling_dictionary", {}) or p.get("dictionary", {})
    validator = MultiStageValidator(user_dictionary=user_dict, use_small_model=use_small_model)
    script_mode = p.get("settings", {}).get("script_mode", "roman")

    validated_words, val_report = validator.validate_and_enhance(raw_words, script_mode=script_mode)

    # Rechunk with the project's current words_per_line
    wpl = p.get("settings", {}).get("words_per_line", 3)
    engine = HinglishEngine(project_dictionary=user_dict)
    new_blocks = engine.chunk_into_caption_blocks(validated_words, words_per_line=wpl)

    p["caption_blocks"] = new_blocks
    p["raw_words"] = validated_words
    p["validation_report"] = val_report.to_dict()
    store.save_project(project_id, p)
    return p


# --- Rechunk Captions into Custom Words Per Block ---
@app.post("/api/projects/{project_id}/rechunk")
def rechunk_project(project_id: str, words_per_block: int = 3):
    p = store.get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    n = max(1, min(10, words_per_block))
    raw_words = p.get("raw_words", [])
    if not raw_words:
        for b in p.get("caption_blocks", []):
            raw_words.extend(b.get("words", []))

    words_only = [w for w in raw_words if w.get("type") != "spacing"]
    new_blocks = []
    for i in range(0, len(words_only), n):
        chunk = words_only[i:i + n]
        if not chunk:
            continue
        start = chunk[0].get("start", 0.0)
        end = chunk[-1].get("end", start + 0.2)
        text = " ".join([w.get("text", "") for w in chunk])
        new_blocks.append({
            "id": f"cap_{len(new_blocks) + 1}",
            "start": round(start, 2),
            "end": round(max(start + 0.2, end), 2),
            "text": text,
            "words": chunk
        })

    p["caption_blocks"] = new_blocks
    if "settings" not in p:
        p["settings"] = {}
    p["settings"]["words_per_line"] = n
    store.save_project(project_id, p)
    return p


# --- Dictionary / "Remember Spelling" ---
class SpellingPayload(BaseModel):
    find: str
    replace: str

@app.post("/api/projects/{project_id}/spelling")
def save_spelling(project_id: str, payload: SpellingPayload):
    updated = store.save_spelling(project_id, payload.find, payload.replace)
    return {"ok": True, "dictionary": updated}


# --- Custom Styles & Fonts ---
@app.get("/api/styles")
def get_custom_styles():
    return store.list_custom_styles()

class StylePayload(BaseModel):
    name: str
    config: Dict[str, Any]

@app.post("/api/styles")
def save_style(payload: StylePayload):
    res = store.save_custom_style(payload.name, payload.config)
    return {"ok": True, "styles": res}

@app.post("/api/fonts/upload")
async def upload_custom_font(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".ttf", ".otf", ".woff", ".woff2"):
        raise HTTPException(status_code=400, detail="Only .ttf, .otf, .woff, .woff2 fonts accepted")
    font_id = f"font_{uuid.uuid4().hex[:8]}{ext}"
    dest = os.path.join(FONTS_DIR, font_id)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"ok": True, "font_name": os.path.splitext(file.filename)[0], "url": f"/fonts/{font_id}"}


# --- Offline Export Pipeline ---
class ExportPayload(BaseModel):
    project_id: str
    fmt: str  # mp4 | mov | srt | vtt | txt
    resolution: Optional[str] = "0"
    quality: Optional[str] = "high"
    range_on: Optional[bool] = False
    range_from: Optional[float] = 0.0
    range_to: Optional[float] = None
    custom_dir: Optional[str] = None
    custom_filename: Optional[str] = None
    job_id: Optional[str] = None

class RevealPayload(BaseModel):
    path: str

@app.post("/api/reveal")
def reveal_in_system(payload: RevealPayload):
    p = os.path.expanduser(payload.path.strip())
    if os.path.exists(p):
        if sys.platform == "darwin":
            subprocess.run(["open", "-R", p])
        elif sys.platform == "win32":
            subprocess.run(["explorer", f"/select,{p}"])
        else:
            folder = os.path.dirname(p) if os.path.isfile(p) else p
            subprocess.run(["xdg-open", folder])
        return {"ok": True, "path": p}
    raise HTTPException(status_code=404, detail=f"Path not found: {p}")

@app.post("/api/export")
def export_project(payload: ExportPayload):
    p = store.get_project(payload.project_id)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")

    r_from = payload.range_from if payload.range_on else 0.0
    r_to = payload.range_to if payload.range_on else None

    caption_blocks = p.get("caption_blocks", [])
    style = p.get("style", {})
    duration = p.get("duration", 14.0)

    # Resolve target save directory
    target_dir = EXPORTS_DIR
    if payload.custom_dir and payload.custom_dir.strip():
        user_dir = os.path.expanduser(payload.custom_dir.strip())
        try:
            os.makedirs(user_dir, exist_ok=True)
            target_dir = user_dir
        except Exception:
            target_dir = EXPORTS_DIR

    base_title = payload.custom_filename.strip() if payload.custom_filename and payload.custom_filename.strip() else p['name']
    safe_title = "".join(c for c in base_title if c.isalnum() or c in (" ", "-", "_", ".")).strip()
    if not safe_title:
        safe_title = p['name']

    resp_headers = {
        "Access-Control-Expose-Headers": "X-Saved-Path"
    }

    def on_export_progress(step_key: str, detail: str, pct: float):
        title = "Finalizing Export..." if step_key == "finalizing" else f"Exporting {payload.fmt.upper()}..."
        _set_job(payload.job_id, step_key, title, detail, pct)

    _set_job(payload.job_id, "preparing", f"Preparing {payload.fmt.upper()}...", "Preparing captions & media streams...", 3.0)

    # 1. Text / Subtitle Formats
    if payload.fmt == "srt":
        content = generate_srt(caption_blocks, r_from, r_to)
        out_name = f"{safe_title}.srt"
        out_path = os.path.join(target_dir, out_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        _set_job(payload.job_id, "done", "Export Complete!", f"Saved {out_name}", 100.0, done=True)
        resp_headers["X-Saved-Path"] = out_path
        return FileResponse(out_path, filename=out_name, media_type="application/x-subrip", headers=resp_headers)

    elif payload.fmt == "vtt":
        content = generate_vtt(caption_blocks, r_from, r_to)
        out_name = f"{safe_title}.vtt"
        out_path = os.path.join(target_dir, out_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        _set_job(payload.job_id, "done", "Export Complete!", f"Saved {out_name}", 100.0, done=True)
        resp_headers["X-Saved-Path"] = out_path
        return FileResponse(out_path, filename=out_name, media_type="text/vtt", headers=resp_headers)

    elif payload.fmt == "txt":
        content = generate_txt(caption_blocks, r_from, r_to)
        out_name = f"{safe_title}.txt"
        out_path = os.path.join(target_dir, out_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        _set_job(payload.job_id, "done", "Export Complete!", f"Saved {out_name}", 100.0, done=True)
        resp_headers["X-Saved-Path"] = out_path
        return FileResponse(out_path, filename=out_name, media_type="text/plain", headers=resp_headers)

    # 2. Transparent MOV Overlay
    elif payload.fmt == "mov":
        out_name = f"{safe_title}_captions_transparent.mov"
        out_path = os.path.join(target_dir, out_name)
        try:
            LocalRenderer.render_transparent_mov(
                output_path=out_path,
                caption_blocks=caption_blocks,
                style=style,
                duration=duration,
                aspect_ratio=p.get("aspect_ratio", "9:16"),
                range_from=r_from,
                range_to=r_to,
                progress_callback=on_export_progress
            )
        except Exception as e:
            _set_job(payload.job_id, "error", "Export Failed", str(e), None, done=True, error=str(e))
            raise
        _set_job(payload.job_id, "done", "Export Complete!", f"Saved {out_name}", 100.0, done=True)
        resp_headers["X-Saved-Path"] = out_path
        return FileResponse(out_path, filename=out_name, media_type="video/quicktime", headers=resp_headers)

    # 3. Full Burned-in MP4 Video
    elif payload.fmt == "mp4":
        orig_path = p.get("original_media_path")
        if orig_path and os.path.exists(orig_path):
            local_video = orig_path
        else:
            media_url = p.get("media_url", "")
            if media_url.startswith("/uploads/"):
                fname = media_url.replace("/uploads/", "")
                local_video = os.path.join(MEDIA_UPLOAD_DIR, fname)
            elif media_url.startswith("/media/"):
                fname = media_url.replace("/media/", "")
                local_video = os.path.join(STATIC_DIR, "media", fname)
            else:
                raise HTTPException(status_code=400, detail="Media file not found")

        out_name = f"{safe_title}_burned_captions.mp4"
        out_path = os.path.join(target_dir, out_name)
        try:
            LocalRenderer.render_mp4(
                video_path=local_video,
                output_path=out_path,
                caption_blocks=caption_blocks,
                style=style,
                aspect_ratio=p.get("aspect_ratio", "9:16"),
                framing=p.get("framing", "fit"),
                resolution_preset=payload.resolution or "0",
                quality_preset=payload.quality or "high",
                range_from=r_from,
                range_to=r_to,
                progress_callback=on_export_progress
            )
        except Exception as e:
            _set_job(payload.job_id, "error", "Export Failed", str(e), None, done=True, error=str(e))
            raise
        _set_job(payload.job_id, "done", "Export Complete!", f"Saved {out_name}", 100.0, done=True)
        resp_headers["X-Saved-Path"] = out_path
        return FileResponse(out_path, filename=out_name, media_type="video/mp4", headers=resp_headers)

    else:
        raise HTTPException(status_code=400, detail="Invalid export format")


# --- Mount Static and Upload Folders ---
app.mount("/uploads", StaticFiles(directory=MEDIA_UPLOAD_DIR), name="uploads")
app.mount("/fonts", StaticFiles(directory=FONTS_DIR), name="fonts")
app.mount("/sfx", StaticFiles(directory=os.path.join(STATIC_DIR, "sfx")), name="sfx")
app.mount("/media", StaticFiles(directory=os.path.join(STATIC_DIR, "media")), name="media")
app.mount("/css", StaticFiles(directory=os.path.join(STATIC_DIR, "css")), name="css")
app.mount("/js", StaticFiles(directory=os.path.join(STATIC_DIR, "js")), name="js")

@app.get("/")
def serve_index():
    return FileResponse(
        os.path.join(STATIC_DIR, "index.html"),
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )
