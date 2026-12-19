"""Single-worker public mode. Private files live in one directory per browser session."""

import asyncio
from contextvars import ContextVar
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import time
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from src.storage.project_store import ProjectStore
from src.export.sound import CATALOG
from src.export.motion import EFFECTS

HOSTED = os.getenv("CAPBOX_HOSTED") == "1"
ROOT = Path(os.environ.get("CAPBOX_DATA", "data/hosted")) / "sessions"
SECURE = os.getenv("CAPBOX_SECURE_COOKIE", "1") != "0"
TTL = 86400
workspace = ContextVar("workspace", default=None)
busy = asyncio.Semaphore(1)
last_cleanup = 0


class Workspace:
    def __init__(self, folder):
        self.folder = folder
        self.store = ProjectStore(str(folder / "projects"), create=False)
        self.uploads = folder / "uploads"
        self.exports = folder / "exports"

    def ensure(self):
        for directory in (self.uploads, self.exports, Path(self.store.projects_dir)):
            directory.mkdir(parents=True, exist_ok=True)
        os.utime(self.folder, None)


def cleanup():
    global last_cleanup
    now = time.time()
    if now - last_cleanup < 900:
        return
    last_cleanup = now
    if ROOT.exists():
        for directory in ROOT.iterdir():
            if directory.is_dir() and directory.stat().st_mtime < now - TTL:
                shutil.rmtree(directory, ignore_errors=True)


def error(message, code):
    return JSONResponse({"detail": message}, status_code=code)


async def guard(request, call_next):
    path = request.url.path
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if (
            origin and urlsplit(origin).netloc != request.headers.get("host")
        ) or request.headers.get("sec-fetch-site") == "cross-site":
            return error("Use Capbox from its own site.", 403)
    if not HOSTED:
        return await call_next(request)
    if path.startswith(("/api/reveal", "/api/styles", "/api/fonts")) or path.endswith(
        "/validate"
    ):
        return error("Unavailable in hosted mode.", 404)
    token = request.cookies.get("capbox", "")
    valid = re.fullmatch("[a-f0-9]{64}", token)
    if not path.startswith(("/api/", "/uploads/")):
        response = await call_next(request)
        if path == "/studio":
            response.set_cookie(
                "capbox",
                token if valid else secrets.token_hex(32),
                httponly=True,
                secure=SECURE,
                samesite="lax",
                max_age=TTL,
            )
        return response
    if not valid:
        return error(
            "Open the studio to start a session. Cookies must be enabled.", 403
        )
    if request.method in ("POST", "PUT", "PATCH"):
        size = request.headers.get("content-length", "")
        limit = (101 if path == "/api/projects/upload" else 2) * 1024**2
        if not size.isdigit() or int(size) > limit:
            return error("Request too large. The upload limit is 100 MB.", 413)
    root = ROOT / hashlib.sha256(token.encode()).hexdigest()
    env = Workspace(root)
    heavy = request.method == "POST" and (
        path in ("/api/projects/upload", "/api/export", "/api/projects/sample")
        or path.endswith("/retranscribe")
    )
    if heavy and busy.locked():
        return error("Capbox is processing another clip. Try again shortly.", 429)
    if heavy:
        await busy.acquire()
    key = workspace.set(env)
    try:
        if heavy:
            await asyncio.to_thread(cleanup)
            env.ensure()
            if (
                path in ("/api/projects/upload", "/api/projects/sample")
                and len(list((root / "projects").glob("*.json"))) >= 10
            ):
                return error(
                    "Remove a project before adding more. This session holds 10 projects.",
                    429,
                )
        if request.method == "PUT" and root.exists():
            os.utime(root, None)
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        if "x-saved-path" in response.headers:
            del response.headers["x-saved-path"]
        return response
    finally:
        workspace.reset(key)
        if heavy:
            busy.release()


def validate_update(data, duration):
    if not HOSTED:
        return
    try:
        style = data.get("style", {})
        if not all(
            isinstance(v, (str, int, float, bool)) and len(str(v)) <= 512
            for key, v in style.items() if key != "font_motions"
        ):
            raise ValueError
        allowed = EFFECTS | {"preset", "off"}
        if style.get("word_motion", "preset") not in allowed:
            raise ValueError
        overrides = style.get("font_motions", {})
        if not isinstance(overrides, dict) or len(overrides) > 48 or not all(
            re.fullmatch(r"[a-zA-Z0-9 ]{1,64}", name) and effect in allowed
            for name, effect in overrides.items()
        ):
            raise ValueError
        for k, low, high in [
            ("font_size", 60, 155),
            ("position_y", 15, 90),
            ("keyword_scale", 0.5, 2.5),
            ("outline_width", 0, 4),
            ("glow_percent", 0, 100),
        ]:
            if k in style and not low <= style[k] <= high:
                raise ValueError
        if not re.fullmatch(r"[a-zA-Z0-9 ]{1,64}", style.get("font_family", "Inter")):
            raise ValueError
        for k in ("text_color", "active_color", "keyword_color", "outline_color"):
            if k in style and not re.fullmatch("#[a-fA-F0-9]{6}", style[k]):
                raise ValueError
        blocks = data.get("caption_blocks", [])
        if len(blocks) > 3000:
            raise ValueError
        for b in blocks:
            if (
                not 0 <= b["start"] < b["end"] <= duration + 1
                or len(b["words"]) > 24
                or len(b["text"]) > 512
            ):
                raise ValueError
            for w in b["words"]:
                if (
                    not isinstance(w["text"], str)
                    or len(w["text"]) > 128
                    or not 0 <= w["start"] <= w["end"] <= duration + 1
                ):
                    raise ValueError
        track = data.get("sfx_track") or {}
        if track:
            if not isinstance(track.get("enabled", True), bool):
                raise ValueError
            if (
                track["id"] not in ("", "flow", "punchy", "playful", *CATALOG)
                or not 0 <= track["volume"] <= 100
            ):
                raise ValueError
            events = track.get("events", [])
            if len(events) > 6000 or not isinstance(events, list) or "times" in track:
                raise ValueError
            for cue in events:
                if (
                    cue["id"] not in CATALOG
                    or not 0 <= cue["time"] <= duration + 1
                    or not 0 <= cue["gain"] <= 1
                ):
                    raise ValueError
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        raise HTTPException(422, "Check the caption length, timing and style values.")
