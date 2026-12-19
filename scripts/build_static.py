"""Build a self-contained site without installing any Python or Node packages."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["CAPBOX_STATIC"] = "1"
from src import site_html as site

CACHE = ROOT / ".browser-cache"
DEST = ROOT / "dist"
VENDOR = DEST / "vendor"
MODEL = "https://huggingface.co/Xenova/whisper-tiny/resolve/5332fcc35e32a33b86612b9a57a89be7906102b1/"
archives = {
    "mediabunny-1.66.8.tgz": ("mediabunny", ["dist/bundles/mediabunny.min.mjs"]),
    "huggingface-transformers-3.8.1.tgz": (
        "@huggingface/transformers",
        [
            "dist/transformers.min.js",
            "dist/ort-wasm-simd-threaded.jsep.mjs",
            "dist/ort-wasm-simd-threaded.jsep.wasm",
        ],
    ),
}


def copy_asset(digest, name):
    path = CACHE / name
    if name in archives:
        package, files = archives[name]
        url = (
            f"https://registry.npmjs.org/{package}/-/{name.replace('huggingface-','')}"
        )
    else:
        base = (
            MODEL
            if "/whisper-tiny/" in name
            else "https://huggingface.co/Xenova/whisper-small/resolve/2d67713f236afa48a18992566e7647f6ca848e13/"
        )
        url = base + name.split("/", 3)[-1]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        path.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading", name, flush=True)
        urllib.request.urlretrieve(url, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {name}")
    if name in archives:
        with tarfile.open(path) as archive:
            for file in files + ["LICENSE"]:
                out = name + ".LICENSE" if file == "LICENSE" else Path(file).name
                (VENDOR / out).write_bytes(
                    archive.extractfile("package/" + file).read()
                )
    else:
        (DEST / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, DEST / name)


if __name__ == "__main__":
    VENDOR.mkdir(parents=True, exist_ok=True)
    model_sizes = {}
    for line in (ROOT / "scripts/assets.sha256").read_text().splitlines():
        digest, name = line.split()
        copy_asset(digest, name)
        if name.startswith("models/"):
            _, org, model, file = name.split("/", 3)
            model_sizes.setdefault(f"{org}/{model}", {})[file] = (DEST / name).stat().st_size
    for directory in ("js", "css", "media", "sfx"):
        shutil.copytree(
            ROOT / "static" / directory,
            DEST / directory,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("sample.wav", ".DS_Store"),
        )
    (DEST / "js/model-sizes.js").write_text(
        "export default " + json.dumps(model_sizes, indent=2) + "\n"
    )
    for license in (ROOT / "data/custom_fonts").glob("*-OFL.txt"):
        shutil.copyfile(license, DEST / "media/fonts" / license.name)
    for name, body in [
        ("", site.home()),
        ("studio", site.studio()),
        ("terms", site.policy(False)),
        ("privacy", site.policy(True)),
    ]:
        (DEST / name).mkdir(exist_ok=True)
        (DEST / name / "index.html").write_text(body)
    if site.VERIFY:
        (DEST / "ads.txt").write_text(site.ADS_TXT)
    else:
        (DEST / "ads.txt").unlink(missing_ok=True)
    print("Built", DEST)
