"""
Offline Integration Test: Full Start -> Edit -> Export Flow.
Requirement: Full workflow runs with zero outbound connections,
no credentials, no login step, and no paywall gates anywhere.
"""

import os
import socket
import pytest
from fastapi.testclient import TestClient

from src.server import app

client = TestClient(app)


def test_offline_full_start_to_export_flow(monkeypatch):
    """
    Simulates a network-blocked environment by intercepting socket.connect to non-local addresses.
    Asserts complete flow functions 100% locally.
    """
    # Guard against any outbound external socket connection
    orig_connect = socket.socket.connect

    def guarded_connect(self, address):
        host = address[0]
        # Only permit localhost / 127.0.0.1 or unix sockets
        if host not in ("127.0.0.1", "localhost", "::1", "testserver"):
            raise ConnectionRefusedError(f"Outbound network call blocked in offline mode to {host}")
        return orig_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    # 1. Start: Initialize sample project
    res_start = client.post("/api/projects/sample")
    assert res_start.status_code == 200
    project = res_start.json()
    project_id = project["id"]
    assert project["name"] == "Sample clip"
    assert len(project["caption_blocks"]) > 0

    # 2. Edit: Add styling, spelling override, and edit caption text
    res_spelling = client.post(f"/api/projects/{project_id}/spelling", json={
        "find": "hai",
        "replace": "Hai"
    })
    assert res_spelling.status_code == 200

    # Update project state
    project["style"]["font_family"] = "Baloo 2"
    project["style"]["active_color"] = "#D4FF3F"
    project["caption_blocks"][0]["text"] = "Edited first caption"
    res_update = client.put(f"/api/projects/{project_id}", json=project)
    assert res_update.status_code == 200

    # 3. Export: SRT export
    res_srt = client.post("/api/export", json={
        "project_id": project_id,
        "fmt": "srt"
    })
    assert res_srt.status_code == 200
    assert "Edited first caption" in res_srt.text
    # Assert no watermark or signup redirects
    assert "shabd.io" not in res_srt.text.lower()

    # 4. Export: TXT export
    res_txt = client.post("/api/export", json={
        "project_id": project_id,
        "fmt": "txt"
    })
    assert res_txt.status_code == 200
    assert "Edited first caption" in res_txt.text

    # 5. Export: VTT export
    res_vtt = client.post("/api/export", json={
        "project_id": project_id,
        "fmt": "vtt"
    })
    assert res_vtt.status_code == 200
    assert "WEBVTT" in res_vtt.text

    # 6. Verify status endpoint confirms offline mode
    res_status = client.get("/api/status")
    assert res_status.status_code == 200
    status = res_status.json()
    assert status["offline"] is True
    assert status["export_unlocked"] is True
