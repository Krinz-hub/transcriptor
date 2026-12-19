import wave

from fastapi.testclient import TestClient
import numpy as np

from src import server, hosted, site_html
from src.export.sound import make_stem, CATALOG, RATE


def test_varied_effects_and_trim(tmp_path):
    track = {
        "id": "flow",
        "volume": 20,
        "events": [
            {"time": 0.97, "id": "ui_tap_01", "gain": 0.8},
            {"time": 2.1, "id": "trans_swoosh_01", "gain": 0.5},
        ],
    }

    def samples(name, start, duration):
        path = tmp_path / name
        assert make_stem(path, track, start, duration)
        with wave.open(str(path), "rb") as f:
            return np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")

    all_samples = samples("mix.wav", 0, 3)
    assert all_samples.size == 3 * RATE
    assert not all_samples[: int(0.95 * RATE)].any()
    assert all_samples[RATE : RATE + 4000].any()
    assert all_samples[2 * RATE :].any()
    assert np.array_equal(samples("trim.wav", 1, 1), all_samples[RATE : 2 * RATE])
    assert not make_stem(tmp_path / "mute.wav", {**track, "volume": 0}, 0, 3)
    for path in CATALOG.values():
        with wave.open(str(path), "rb") as f:
            assert (f.getsampwidth(), f.getnchannels(), f.getframerate()) == (
                2,
                1,
                RATE,
            )


def test_browser_build_and_ad_gate(monkeypatch):
    monkeypatch.setattr(site_html, "BROWSER", True)
    monkeypatch.setattr(site_html, "ADS", False)
    assert 'data-mode="device"' in site_html.studio()
    assert "adsbygoogle.js" not in site_html.home()
    assert "/studio/?sample=1" in site_html.home()
    assert "IndexedDB" in site_html.policy(True)
    monkeypatch.setattr(site_html, "ADS", True)
    assert "adsbygoogle.js" in site_html.home()
    assert "adsbygoogle.js" not in site_html.studio()


def test_private_sessions_and_audio_export(tmp_path, monkeypatch):
    monkeypatch.setattr(hosted, "ROOT", tmp_path)
    monkeypatch.setattr(hosted, "HOSTED", True)
    monkeypatch.setattr(server, "HOSTED", True)
    with TestClient(server.app, base_url="https://testserver") as client:
        assert client.get("/api/projects").status_code == 403
        client.get("/studio")
        assert client.post("/api/reveal", json={"path": "/"}).status_code == 404
        p = client.post("/api/projects/sample").json()
        url = "/api/projects/" + p["id"]
        assert (
            client.put(
                url,
                json={
                    "sfx_track": {
                        "id": "flow",
                        "events": [{"time": 3, "id": "bad", "gain": 1}],
                        "volume": 20,
                    }
                },
            ).status_code
            == 422
        )
        track = {
            "id": "flow",
            "events": [{"time": 3, "id": "ui_tap_01", "gain": 1}],
            "volume": 20,
        }
        assert client.put(url, json={"sfx_track": track}).status_code == 200
        assert client.get(url).json()["sfx_track"] == track
        response = client.post(
            "/api/export", json={"project_id": p["id"], "fmt": "m4a"}
        )
        assert response.status_code == 200
        assert b"ftyp" in response.content[:16]
        assert not list(tmp_path.glob("*/exports/*"))
        client.cookies.clear()
        client.get("/studio")
        assert client.get(url).status_code == 404
        assert client.get("/api/projects").json() == []
