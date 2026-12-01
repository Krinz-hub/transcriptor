"""
Test Suite: Section 2.4 - Export Pipeline & Codecs
Spec Reference: CLONE_SPEC.md Section 2.4 & Section 5.1/5.2
Tests:
- SRT formatting: sequential index, HH:MM:SS,mmm timestamps, text, blank line.
- VTT formatting: WEBVTT header, HH:MM:SS.mmm timestamps.
- TXT plain transcript.
- Sub-clip range export (range_from, range_to).
- Transparent MOV rendering (alpha channel verification).
- Burned-in MP4 rendering with FFmpeg.
"""

import os
import subprocess
import json
import pytest
from src.export.subtitle_writer import generate_srt, generate_vtt, generate_txt
from src.export.renderer import LocalRenderer

SAMPLE_VIDEO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static", "media", "sample.mp4"))


@pytest.fixture
def sample_blocks():
    return [
        {
            "id": "c1",
            "start": 0.5,
            "end": 2.0,
            "text": "Namaste dosto aaj",
            "words": [
                {"text": "Namaste", "start": 0.5, "end": 1.0},
                {"text": "dosto", "start": 1.0, "end": 1.5},
                {"text": "aaj", "start": 1.5, "end": 2.0}
            ]
        },
        {
            "id": "c2",
            "start": 2.5,
            "end": 4.0,
            "text": "video dekhenge",
            "words": [
                {"text": "video", "start": 2.5, "end": 3.2},
                {"text": "dekhenge", "start": 3.2, "end": 4.0}
            ]
        }
    ]


def test_section_2_4_srt_export(sample_blocks):
    srt = generate_srt(sample_blocks)
    lines = srt.strip().split("\n")
    assert lines[0] == "1"
    assert "00:00:00,500 --> 00:00:02,000" in lines[1]
    assert lines[2] == "Namaste dosto aaj"
    assert lines[3] == ""
    assert lines[4] == "2"


def test_section_2_4_vtt_export(sample_blocks):
    vtt = generate_vtt(sample_blocks)
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.500 --> 00:00:02.000" in vtt


def test_section_2_4_txt_export(sample_blocks):
    txt = generate_txt(sample_blocks)
    assert txt == "Namaste dosto aaj video dekhenge"


def test_section_2_4_range_subclip_export(sample_blocks):
    # Sub-range from 2.0s to 4.0s should include only block 2
    srt_sub = generate_srt(sample_blocks, range_from=2.0, range_to=4.0)
    assert "video dekhenge" in srt_sub
    assert "Namaste" not in srt_sub


def test_section_2_4_transparent_mov_alpha(sample_blocks):
    out_mov = "/tmp/test_export_alpha.mov"
    if os.path.exists(out_mov):
        os.remove(out_mov)

    LocalRenderer.render_transparent_mov(
        output_path=out_mov,
        caption_blocks=sample_blocks,
        style={"font_family": "Arial", "font_size": 80, "text_color": "#FFFFFF", "position_y": 80},
        duration=3.0,
        aspect_ratio="9:16"
    )

    assert os.path.exists(out_mov)
    # Check with ffprobe that video stream has alpha channel
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_name,pix_fmt",
        "-of", "json",
        out_mov
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, check=True)
    probe = json.loads(res.stdout.decode('utf-8'))
    streams = probe.get("streams", [])
    assert len(streams) > 0
    pix_fmt = streams[0].get("pix_fmt", "")
    assert "yuva" in pix_fmt or "rgba" in pix_fmt, f"Output must have alpha channel, got: {pix_fmt}"


def test_section_2_4_mp4_render(sample_blocks):
    if not os.path.exists(SAMPLE_VIDEO):
        pytest.skip("sample.mp4 not present")

    out_mp4 = "/tmp/test_export_video.mp4"
    if os.path.exists(out_mp4):
        os.remove(out_mp4)

    LocalRenderer.render_mp4(
        video_path=SAMPLE_VIDEO,
        output_path=out_mp4,
        caption_blocks=sample_blocks,
        style={"font_family": "Arial", "font_size": 80, "text_color": "#FFFFFF", "position_y": 80},
        aspect_ratio="9:16",
        framing="fit",
        range_from=0.0,
        range_to=2.0
    )

    assert os.path.exists(out_mp4)
    assert os.path.getsize(out_mp4) > 10000


def test_section_2_4_custom_export_location(sample_blocks):
    from fastapi.testclient import TestClient
    from src.server import app, store

    # Create dummy project
    p = store.create_project(
        name="CustomLocTest",
        media_url="/media/sample.mp4",
        duration=5.0,
        transcript_data={"caption_blocks": sample_blocks, "words": []}
    )

    client = TestClient(app)
    custom_dir = "/tmp/studio_custom_export_test"
    custom_name = "my_custom_subtitles"

    res = client.post("/api/export", json={
        "project_id": p["id"],
        "fmt": "srt",
        "custom_dir": custom_dir,
        "custom_filename": custom_name
    })

    assert res.status_code == 200
    expected_file = os.path.join(custom_dir, f"{custom_name}.srt")
    assert os.path.exists(expected_file)
    with open(expected_file, "r", encoding="utf-8") as f:
        content = f.read()
    assert "Namaste dosto aaj" in content
    assert res.headers.get("X-Saved-Path") == expected_file

    # Clean up
    if os.path.exists(expected_file):
        os.remove(expected_file)
    if os.path.exists(custom_dir):
        os.rmdir(custom_dir)
    store.delete_project(p["id"])


def test_section_2_4_transparent_mov_customized_active_word(sample_blocks):
    """
    Verifies that the exported transparent MOV overlay contains the customized
    active-word color (e.g. lime #D4FF3F) and outlines rather than plain static text.
    """
    out_mov = "/tmp/test_export_customized_alpha.mov"
    if os.path.exists(out_mov):
        os.remove(out_mov)

    custom_style = {
        "font_family": "Baloo 2",
        "font_size": 120,
        "text_case": "upper",
        "text_color": "#FFFFFF",
        "active_color": "#D4FF3F",
        "keyword_color": "#FFDF00",
        "outline_width": 3.0,
        "outline_color": "#000000",
        "shadow_percent": 30,
        "position_y": 80
    }

    LocalRenderer.render_transparent_mov(
        output_path=out_mov,
        caption_blocks=sample_blocks,
        style=custom_style,
        duration=3.0,
        aspect_ratio="16:9"
    )

    assert os.path.exists(out_mov)

    # Extract frame at 1.2s (during "dosto" active state)
    out_frame = "/tmp/test_export_customized_frame.png"
    if os.path.exists(out_frame):
        os.remove(out_frame)

    subprocess.run([
        "ffmpeg", "-y",
        "-ss", "1.2",
        "-i", out_mov,
        "-vframes", "1",
        out_frame
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

    assert os.path.exists(out_frame)

    from PIL import Image
    im = Image.open(out_frame)
    assert im.mode == "RGBA"

    colors = im.getcolors(maxcolors=20000)
    # 1. Has transparent background
    has_alpha_zero = any(c[1][3] == 0 for c in colors)
    assert has_alpha_zero, "MOV overlay must have transparent background"

    # 2. Has customized active lime color (#D4FF3F)
    has_active_lime = any(c[1][:3] == (212, 255, 63) for c in colors if c[1][3] > 0)
    assert has_active_lime, "MOV overlay must contain active-word highlight color #D4FF3F"

    # 3. Has base text color (#FFFFFF)
    has_white_text = any(c[1][:3] == (255, 255, 255) for c in colors if c[1][3] > 0)
    assert has_white_text, "MOV overlay must contain base text color #FFFFFF"

    # Clean up
    if os.path.exists(out_mov):
        os.remove(out_mov)
    if os.path.exists(out_frame):
        os.remove(out_frame)

