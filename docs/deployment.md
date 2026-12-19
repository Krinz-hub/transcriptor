# Deploying Capbox

## Deploy on Vercel

The [Vercel configuration](../vercel.json) runs `python3 scripts/build_static.py` and serves `dist/`. The site uses the visitor’s browser to transcribe and render media. The build downloads and verifies the speech models from Hugging Face and the runtime packages from npm.

From the directory containing `vercel.json`, run the [Vercel CLI](https://vercel.com/docs/cli/deploy) and sign in when prompted.

```sh
npx vercel@latest --prod
```

Choose the intended project and use the current folder as the root. Keep the build settings from `vercel.json`. For Git deployments, push the updated source to your repository and select its root in [Vercel](https://vercel.com/new). The full static archive includes a 157 MB model, so use the small source package or the repository for the [source upload](https://vercel.com/docs/limits).

After deployment, check `/studio/`, `/privacy/` and `/terms/`. Test a fresh English and Hinglish transcription and an MP4 export. Keep ads disabled during testing. [Vercel’s fair use guidelines](https://vercel.com/docs/limits/fair-use-guidelines) require Pro or Enterprise for commercial use, including AdSense.

## Alternative hosting with Firebase

1. Create a new project in the [Firebase console](https://console.firebase.google.com/) and copy the project ID from Project settings. Use a dedicated project because deploying replaces the current version of its default Hosting site.
2. From the repository root, run the command below with your project ID. It requires Python 3 and npm with npx. The script builds the browser app, runs the Firebase CLI with Node 22, prompts for Google sign-in and publishes only `dist/` using [firebase.json](../firebase.json). You can skip Firebase initialization.

   ```sh
   sh scripts/deploy_firebase.sh YOUR_PROJECT_ID
   ```

3. Open the Hosting URL printed by the CLI. Test a short English clip and a Hinglish clip in a fresh browser profile and export a captioned video. Repeat the same command to publish changes.

Use the [Hosting usage dashboard](https://firebase.google.com/docs/hosting/usage-quotas-pricing) to track bandwidth. Fresh browsers download speech models on demand. A small test group can use the free transfer allowance quickly. The static site leaves Turbo on your computer. Ads remain off by default.

## Preferred static build

1. Run `python3 scripts/build_static.py` from a fresh checkout with Python 3.12. The first build requires access to npm and Hugging Face. Keep the verified cache in `.browser-cache/` between builds. The build uses [Transformers.js](https://github.com/huggingface/transformers.js), [Whisper Tiny](https://huggingface.co/Xenova/whisper-tiny), [Whisper Small](https://huggingface.co/Xenova/whisper-small) and [Mediabunny](https://github.com/Vanilagy/mediabunny). Version pins and checksums are in the build script and `scripts/assets.sha256`.
2. Publish just `dist/` at the root of an HTTPS site. Serve directory indexes for `/studio/`, `/privacy/` and `/terms/`. Use a static host or object storage with a CDN that accepts individual files of at least 157 MB. The total folder is about 306 MiB. Disable HTML fallback for missing models. Serve .wasm as application/wasm, .mjs and .js as JavaScript, and .onnx as binary. Support byte ranges for video.
3. Revalidate HTML and JavaScript when deploying. Cache models, fonts and runtime assets and invalidate on upgrades. The homepage is about 147 KB before compression. First recognition downloads roughly 65 MB for Tiny or 275 MB for Small. Automatic Hindi detection may download both. Selecting Hinglish up front skips Tiny. Model caching depends on browser quotas. Bandwidth and storage still cost money.
4. Use deterministic builds from a clean checkout. Verify `/studio/` with the Network panel before launch. A sample project should open without model requests. With a real file there should be no recording upload, API routes or external inference calls. Check editing, reloading, deleting, SRT, mixed WAV and a video export. WebCodecs support and free RAM vary. Recommend desktop Chrome or Edge and 720p for short clips.
5. Review asset rights, including the original sample voice and sound library, before commercial use. Replace any unlicensed assets. Review the draft privacy and terms pages, add your business and contact information, and reflect the host's logging practices. Browser storage is origin-specific. Use an isolated, ad-free studio origin if integrating third-party homepage scripts. Never put third-party scripts into the editor.

## Google AdSense

Ads start disabled. There is no ad account or approval included. The settings below are build-time environment variables for the static site and runtime environment variables for Compose.

- Set `CAPBOX_ADSENSE` to your own ca-pub- identifier with 16 digits. Rebuild and verify the account meta tag and root ads.txt entry against your account. Follow [Google's site verification](https://support.google.com/adsense/answer/13996652?hl=en-GB) and [site review process](https://support.google.com/adsense/answer/12131223?hl=en-TK).
- Configure applicable disclosures and consent handling before enabling ads. Review [Google’s consent requirements](https://support.google.com/adsense/answer/13554116?hl=en-GB) for the EEA, UK and Switzerland. The ready flag does not implement a consent platform.
- After approval, configure a responsive display unit with `CAPBOX_AD_SLOT` (10 digits), then set `CAPBOX_ADS_READY=1` and rebuild. Keep automatic ads off. The manual placement appears between instructions and FAQs and stays away from project actions. See [ad placement policies](https://support.google.com/adsense/answer/1346295?ctx=as2).
- To stop ads set the ready flag to 0, rebuild and invalidate cached HTML. Verification can remain active.

## Optional server processing

```sh
CAPBOX_SECURE_COOKIE=0 docker compose up -d --build --wait
```

Use that command only for an HTTP loopback preview at port 8080. For HTTPS keep secure cookies enabled by default. Deploy behind a TLS reverse proxy preserving Host, with body limits, rate limiting, processing timeouts, disk quotas and monitoring. Do not expose the development server. Check `/healthz`. Compose uses one worker, a non-root read-only container, writable temporary storage, private project and model volumes, 2 CPUs and 4 GiB RAM. Start with low traffic. Do not add replicas without replacing the in-process job tracking, concurrency control and storage.

This mode uploads recordings to the host. One heavy task runs at a time. The current limits are 100 MiB, three minutes, 4K area and 10 projects per anonymous session. A browser cookie grants access. Export responses are temporary. Inactive folders are swept after 24 hours on subsequent processing requests, so an idle installation can retain recordings longer. Configure scheduled deletion if a strict expiry is required. Public launch still needs operational review and abuse controls.
