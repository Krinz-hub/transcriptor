"""Public pages stay independent of the studio, user recordings and model downloads."""

from pathlib import Path
import os
import re

BROWSER = os.getenv("CAPBOX_STATIC") == "1"
HOSTED = not BROWSER and os.getenv("CAPBOX_HOSTED") == "1"
STATIC = Path(__file__).resolve().parents[1] / "static"
PUBLISHER = os.getenv("CAPBOX_ADSENSE", "")
SLOT = os.getenv("CAPBOX_AD_SLOT", "")
VERIFY = (HOSTED or BROWSER) and bool(re.fullmatch("ca-pub-[0-9]{16}", PUBLISHER))
ADS = (
    VERIFY
    and bool(re.fullmatch("[0-9]{10}", SLOT))
    and os.getenv("CAPBOX_ADS_READY") == "1"
)
STORAGE = (
    "Your recordings are uploaded to this server. Projects are tied to this browser by a session cookie. "
    "Download your work before leaving. Inactive folders are cleared after 24 hours during subsequent use."
    if HOSTED
    else "Recordings and projects are saved on the computer running Capbox. They stay there until removed."
)


ADS_TXT = f"google.com, {PUBLISHER[3:]}, DIRECT, f08c47fec0942fa0\n"
if BROWSER:
    STORAGE = "Your recordings and captions stay in this browser on this device. Capbox downloads a speech model on first use. Clearing site data or running out of space can remove projects."


def home():
    html = (STATIC / "home.html").read_text().replace("<!--storage-->", STORAGE)
    if VERIFY:
        html = html.replace(
            "<!--publisher-->",
            f'<meta name="google-adsense-account" content="{PUBLISHER}">',
        )
    if ADS:
        html = html.replace(
            "<!--ad-slot-->",
            f"""<aside class="wrap" style="text-align:center;margin-bottom:60px">
        <small>Advertisements</small>
        <script async crossorigin="anonymous" src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={PUBLISHER}"></script>
        <ins class="adsbygoogle" style="display:block;min-height:100px" data-ad-client="{PUBLISHER}"
         data-ad-slot="{SLOT}" data-ad-format="auto" data-full-width-responsive="true"></ins>
        <script>(window.adsbygoogle=window.adsbygoogle||[]).push({{}})</script></aside>""",
        )
    if BROWSER:
        html = (
            html.replace(
                "Turn speech into animated captions.",
                "Make animated captions on your device. Your recordings stay private.",
            )
            .replace(
                "Upload video or audio. Auto-detect listens to the opening minute.",
                "Open a video or audio file. Capbox listens in your browser.",
            )
            .replace("MOV for a transparent overlay,", "WebM where supported,")
            .replace(
                "transparent caption overlay or an M4A audio mix.",
                "or a WAV audio mix.",
            )
            .replace('href="/studio', 'href="/studio/')
        )
    return html


def studio():
    description = (
        "Up to 100 MB · 3 minutes · Stored on this server"
        if HOSTED
        else "Saved on the computer running Capbox"
    )
    if BROWSER:
        description = "Up to 3 min · MP4, WebM, MP3 and WAV where supported"
    return (
        (STATIC / "index.html")
        .read_text()
        .replace("<!--location-->", description)
        .replace("MP4 and M4A", "Video and WAV" if BROWSER else "MP4 and M4A")
        .replace(
            "MP4, MOV, MP3, WAV, voice notes and more",
            (
                '<span class="privacy-note"><i data-icon="lock"></i>Private processing</span>'
                '<span class="privacy-divider"> · </span>Your video never leaves your device'
                if BROWSER
                else "MP4, MOV, MP3, WAV, voice notes and more"
            ),
        )
        .replace(
            "<!--mode-->", "device" if BROWSER else "hosted" if HOSTED else "local"
        )
    )


def policy(privacy):
    title = "Privacy" if privacy else "Terms of use"
    ads = (
        """Google AdSense serves ads on the homepage. Google and its partners may use cookies or similar identifiers to serve, personalize and measure ads. See <a href="https://policies.google.com/technologies/partner-sites">Google’s data practices</a> and <a href="https://myadcenter.google.com/">ad controls</a>."""
        if ADS
        else "Advertising is disabled on this installation."
    )
    body = (
        f"""<h3>Recordings and transcripts</h3><p>{STORAGE} Capbox processes audio with Whisper on the server. It may download model weights from Hugging Face. It does not send recordings there.</p>
    <h3>Managing your projects</h3><p>Remove a project from My projects to delete its working media and transcript. Downloaded files remain on your device. {"Export files are temporary. Clearing cookies loses access to saved sessions." if HOSTED else "Exports remain in the local exports folder."} The studio saves the selected model and spelling corrections in browser storage. Remove saved spellings in Transcription settings.</p>
    <h3>Advertising</h3><p>{ads} The editor does not load advertising scripts.</p>"""
        if privacy
        else """<h3>Your content</h3><p>Only submit recordings you have permission to use. You keep your rights to your content and allow Capbox to process it for transcription, editing and export.</p>
    <h3>Check the result</h3><p>Automatic captions can mishear speech, especially names and mixed languages. Review your text and timing before publication. Keep your own backups.</p>
    <h3>Fair use of the service</h3><p>Do not upload harmful files, interfere with the service or attempt to access another visitor’s projects.</p>"""
    )
    if privacy and BROWSER:
        body = f"""<h3>On-device editing</h3><p>{STORAGE} Capbox stores projects in IndexedDB. Saved spelling corrections remain in this browser until you remove them in Transcription settings or clear site data. Delete individual files in My projects and keep exported backups. Browser caches may retain model files. The site host receives standard requests for the app and model files.</p><h3>Advertising</h3><p>{ads} The studio does not load ads.</p>"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="stylesheet" href="/css/home.css"><title>{title} · Capbox</title></head><body>
    <main class="wrap policy"><a href="/">← Capbox</a><h1>{title}</h1>{body}<a href="/studio">Open studio →</a></main></body></html>"""
