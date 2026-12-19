from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import server
from fastapi.testclient import TestClient
from tempfile import TemporaryDirectory
import subprocess as sp


def run():
    parser = argparse.ArgumentParser(
        description="Run transcription against English and Hinglish excerpts with speech in the first nine seconds."
    )
    parser.add_argument("english", type=Path)
    parser.add_argument("hinglish", type=Path)
    args = parser.parse_args()
    speech = [args.english, args.hinglish]
    failures = []
    with TemporaryDirectory() as tmp, TestClient(
        server.app, raise_server_exceptions=False
    ) as c:
        server.MEDIA_UPLOAD_DIR = server.store.projects_dir = server.EXPORTS_DIR = tmp
        for i, (fmt, extras) in enumerate(
            [
                ("wav", "-ar 8000 -ac 1"),
                ("mp3", "-ar 44100 -ac 2"),
                ("m4a", "-c:a aac"),
                ("aac", "-c:a aac"),
                ("flac", "-sample_fmt s32"),
                ("ogg", "-c:a vorbis -strict experimental -ac 2"),
                ("opus", "-c:a libopus"),
                ("aiff", "-c:a pcm_s16be"),
                ("wma", "-c:a wmav2"),
                ("caf", "-c:a pcm_s16le"),
                ("webm", "-c:a libopus"),
                ("3gp", "-c:a aac"),
                ("wav", "-af volume=-24dB"),
                ("wav", "-af atempo=1.45"),
                ("wav", "-af adelay=2200:all=1"),
                ("wav", "-af aecho=0.8:0.85:120:0.35"),
                ("wav", "-af volume=0"),
                ("wav", "noise"),
                ("wav", "mix"),
                ("wav", "-af atempo=0.75"),
                ("m4a", "-c:a alac"),
                ("wav", "-c:a pcm_f32le"),
            ]
        ):
            target = Path(tmp) / ("input." + fmt)
            args = ["-i", str(speech[i % 2]), "-vn"] + extras.split()
            if extras == "noise":
                args = [
                    "-f",
                    "lavfi",
                    "-i",
                    "anoisesrc=color=pink:amplitude=0.05:duration=5",
                ]
            if extras == "mix":
                args = [
                    "-i",
                    str(speech[0]),
                    "-f",
                    "lavfi",
                    "-i",
                    "anoisesrc=color=pink:amplitude=0.065:duration=9",
                    "-filter_complex",
                    "[0:a][1:a]amix=inputs=2:duration=shortest",
                    "-vn",
                ]
            r = sp.run(["ffmpeg", "-v", "error", "-y", *args, "-t", "9", str(target)])
            if r.returncode:
                failures.append((i, "fixture"))
                continue
            r = c.post(
                "/api/projects/upload",
                files={"file": (target.name, target.read_bytes())},
            )
            if not r.is_success:
                failures.append((i, "upload"))
                print(i, fmt, r.status_code, r.text[-190:], flush=True)
                continue
            p = r.json()
            b = p["caption_blocks"]
            preview = Path(tmp) / Path(p["media_url"]).name
            valid = all(
                0 <= w["start"] < w["end"] <= p["duration"] + 0.08
                for l in b
                for w in l["words"]
            )
            if (
                not preview.exists()
                or not valid
                or (bool(b) != (i not in (16, 17)))
                or (b and p["settings"]["detected"] != ("hi" if i % 2 else "en"))
            ):
                failures.append((i, fmt))
            print(
                i,
                fmt,
                extras,
                "en" if i % 2 == 0 else "hi",
                p["settings"]["detected"],
                len(b),
                valid,
                preview.suffix,
                server.get_media_metadata(str(preview))["codecs"],
                " ".join(l["text"] for l in b)[:88],
                flush=True,
            )
            c.delete("/api/projects/" + p["id"])
    if failures:
        raise SystemExit(f"Failed cases {failures}")


if __name__ == "__main__":
    run()
