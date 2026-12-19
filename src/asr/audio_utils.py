"""
Audio extraction and waveform utilities using ffmpeg.
Extracts 16kHz mono WAV for Whisper ASR and amplitude envelopes for canvas waveforms.
"""

import os
import subprocess
import json
from typing import List, Dict, Any, Optional


def extract_audio_wav(input_media_path: str, output_wav_path: str, duration_sec: Optional[float] = None) -> str:
    """
    Extracts 16kHz mono 16-bit PCM WAV audio from any video/audio container.
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", input_media_path
    ]
    if duration_sec:
        cmd.extend(["-t", str(duration_sec)])
    cmd.extend([
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_wav_path
    ])
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed: {res.stderr.decode('utf-8', errors='ignore')}")
    return output_wav_path


def get_media_metadata(file_path: str) -> Dict[str, Any]:
    """
    Uses ffprobe to obtain duration, width, height, fps, bitrate.
    """
    cmd = [
        "ffprobe", "-v", "error",
        *(['-protocol_whitelist', 'file,pipe', '-format_whitelist',
           'mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,wav,mp3,aac,ogg,flac,aiff,caf,asf,amr']
          if os.getenv("CAPBOX_HOSTED")=="1" else []),
        "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt:stream_disposition=attached_pic:stream_side_data=rotation",
        "-of", "json",
        file_path
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        return {"duration": 0.0, "width": 1920, "height": 1080}
    try:
        data = json.loads(res.stdout.decode('utf-8'))
        fmt = data.get("format", {})
        duration = float(fmt.get("duration", 0.0))
        streams = [st for st in data.get("streams", []) if not st.get("disposition", {}).get("attached_pic")]
        codecs = {st["codec_type"]: st.get("codec_name") for st in streams}
        width = 1920
        height = 1080
        for st in streams:
            if st.get("codec_type") == "video":
                width = int(st.get("width", 1920))
                height = int(st.get("height", 1080))
                if any(int(side.get("rotation", 0)) % 180 for side in st.get("side_data_list", [])):
                    width, height = height, width
                codecs["pix_fmt"] = st.get("pix_fmt")
                break
        return {
            "codecs": codecs,
            "duration": duration,
            "width": width,
            "height": height,
            "size": int(fmt.get("size", 0))
        }
    except Exception:
        return {"duration": 0.0, "width": 1920, "height": 1080}


def extract_waveform_envelope(wav_path: str, points: int = 400) -> List[float]:
    """
    Extracts normalized amplitude peaks [0.0 - 1.0] for the timeline waveform track.
    Reads PCM 16-bit integers and computes RMS/peak per bucket.
    """
    import wave
    import struct
    import math

    if not os.path.exists(wav_path):
        return [0.1] * points

    try:
        with wave.open(wav_path, 'rb') as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            n_frames = wf.getnframes()
            
            if n_frames == 0:
                return [0.0] * points
            
            raw_data = wf.readframes(n_frames)
            # Unpack 16-bit signed ints
            total_samples = n_frames * n_channels
            fmt = f"<{total_samples}h"
            samples = struct.unpack(fmt, raw_data)
            
            # If stereo, take channel 0
            if n_channels > 1:
                samples = samples[::n_channels]
            
            chunk_size = max(1, len(samples) // points)
            envelope = []
            max_val = 1.0
            
            for i in range(points):
                start = i * chunk_size
                end = min(len(samples), start + chunk_size)
                chunk = samples[start:end]
                if not chunk:
                    envelope.append(0.0)
                    continue
                peak = max(abs(s) for s in chunk) / 32768.0
                envelope.append(round(peak, 3))
            
            return envelope
    except Exception:
        return [0.1] * points


def compute_loudness_curve(wav_path: str, hop_sec: float = 0.010, win_sec: float = 0.025, *, samples=None):
    """
    Computes frame-level smoothed perceptual loudness envelope from a 16kHz mono WAV file.
    Uses Stevens' Power Law (loudness = RMS^0.65) to map physical energy to perceptual acoustic flow.
    Research Reference:
      - Stevens, S. S. (1957). 'On the psychophysical law.' Psychological Review.
      - Pfitzinger, H. R. (1998). 'Continuous speech rate perception and measurement.' ICSLP.
    """
    import wave
    import numpy as np

    try:
        if samples is None:
            with wave.open(wav_path, 'rb') as wf:
                sr = wf.getframerate()
                raw = wf.readframes(wf.getnframes())
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            # The transcriber has already decoded the mono 16 kHz signal.
            sr, audio = 16000, samples
        win = int(win_sec * sr)
        hop = int(hop_sec * sr)
        if len(audio) < win:
            return None

        n_hops = (len(audio) - win) // hop
        frames = np.lib.stride_tricks.as_strided(
            audio,
            shape=(n_hops, win),
            strides=(audio.strides[0] * hop, audio.strides[0])
        )
        rms = np.sqrt(np.einsum("ij,ij->i", frames, frames) / win)

        # Smooth with moving average kernel (~60ms) to integrate phone energy
        k_size = max(3, int(0.060 / hop_sec))
        kernel = np.ones(k_size) / float(k_size)
        rms_smooth = np.convolve(rms, kernel, mode='same')

        # Stevens' power law for perceptual acoustic flow
        loudness = np.maximum(rms_smooth, 1e-4) ** 0.65
        return loudness
    except Exception:
        return None


def align_words_to_acoustic_flow(
    seg_start: float,
    seg_end: float,
    words: List[str],
    loudness: Any,
    hop_sec: float = 0.010,
    min_word_dur: float = 0.14,
    vad_silence_trim: bool = False
) -> List[Dict[str, Any]]:
    """
    Dynamically warps word boundaries to track irregular, non-linear speech rates.
    Combines cumulative acoustic energy flow with phonetic complexity weighting:
      - Slow, drawn-out speech / vocal emphasis expands word duration naturally.
      - Rapid speech flurries compress accordingly.
      - Bounded by min_word_dur to maintain visual readability.
      - Optional VAD silence trimming preserves natural pauses before vocal onset.
    Research Reference:
      - Sakoe, H., & Chiba, S. (1978). 'Dynamic programming algorithm optimization for spoken word recognition.'
      - de Jong, N. H., & Wempe, T. (2009). 'Praat script to detect syllable nuclei and measure speech rate automatically.'
      - Bain, M. et al. (2023). 'WhisperX: Time-Accurate Speech Transcription of Long-Form Audio.'
    """
    import re
    import numpy as np

    seg_dur = seg_end - seg_start
    if not words or seg_dur <= 0:
        return []

    # Phonetic base weights
    def get_w(w: str) -> float:
        clean = re.sub(r'[^\w]', '', w)
        if clean.isupper() and len(clean) >= 2:
            return len(clean) * 2.2
        if any(c.isdigit() for c in clean):
            return max(len(clean) * 2.0, 6.0)
        return max(float(len(clean)), 2.2)

    weights = np.array([get_w(w) for w in words], dtype=np.float64)
    total_weight = np.sum(weights) or 1.0

    if loudness is None:
        raw_durs = (weights / total_weight) * seg_dur
        final_durs = np.maximum(raw_durs, min_word_dur)
        final_durs = final_durs * (seg_dur / np.sum(final_durs))
    else:
        s_idx = max(0, int(round(seg_start / hop_sec)))
        e_idx = min(len(loudness), int(round(seg_end / hop_sec)))
        seg_loud = loudness[s_idx:e_idx]

        if vad_silence_trim and len(seg_loud) >= 10:
            noise_floor = np.percentile(seg_loud, 15)
            peak_val = np.max(seg_loud)
            if peak_val > noise_floor * 1.3:
                thresh = noise_floor + (peak_val - noise_floor) * 0.12
                active_frames = np.where(seg_loud > thresh)[0]
                if len(active_frames) > 0:
                    onset_idx = max(0, active_frames[0] - 4)
                    offset_idx = min(len(seg_loud), active_frames[-1] + 5)
                    speech_s = seg_start + onset_idx * hop_sec
                    speech_e = seg_start + offset_idx * hop_sec
                    if (speech_e - speech_s) >= len(words) * min_word_dur:
                        seg_start = speech_s
                        seg_end = speech_e
                        seg_dur = seg_end - seg_start
                        seg_loud = seg_loud[onset_idx:offset_idx]

        if len(seg_loud) < 4:
            raw_durs = (weights / total_weight) * seg_dur
            final_durs = np.maximum(raw_durs, min_word_dur)
            final_durs = final_durs * (seg_dur / np.sum(final_durs))
        else:
            noise_floor = np.percentile(seg_loud, 10)
            seg_flow = np.maximum(seg_loud - noise_floor, 0.005)
            cum_flow = np.cumsum(seg_flow)
            cum_flow = cum_flow / (cum_flow[-1] or 1.0)

            cum_weights = np.cumsum(weights) / total_weight

            raw_times = [seg_start]
            for cw in cum_weights[:-1]:
                f_idx = np.searchsorted(cum_flow, cw)
                t = seg_start + f_idx * hop_sec
                raw_times.append(t)
            raw_times.append(seg_end)

            durations = [raw_times[i+1] - raw_times[i] for i in range(len(words))]
            phonetic_durs = (weights / total_weight) * seg_dur

            # 75% speech energy flow + 25% phonetic duration
            blended_durs = 0.75 * np.array(durations) + 0.25 * phonetic_durs
            clipped = np.maximum(blended_durs, min_word_dur)
            final_durs = clipped * (seg_dur / np.sum(clipped))

    word_tokens = []
    curr = seg_start
    for i, w in enumerate(words):
        dur = float(final_durs[i])
        w_s = round(curr, 3)
        w_e = round(curr + dur, 3)
        word_tokens.append({'text': w, 'start': w_s, 'end': w_e, 'type': 'word'})
        curr = w_e

    if word_tokens:
        word_tokens[-1]['end'] = round(seg_end, 3)

    return word_tokens
