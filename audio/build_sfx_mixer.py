"""Audio prosedural berbasis numpy, disinkronkan ke timeline event konstruksi."""

import argparse
import json
import math
import os
import shutil
import subprocess
import wave
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config as cfg


def _stereo(mix, chunk, t0, sr, pan=0.0):
    start = int(round(t0 * sr))
    n = len(chunk)
    a = max(0, start)
    b = min(len(mix), start + n)
    if b <= a:
        return
    crop = chunk[a - start:b - start]
    left_gain = max(0.0, min(1.0, 0.5 - pan * 0.5))
    right_gain = max(0.0, min(1.0, 0.5 + pan * 0.5))
    mix[a:b, 0] += crop * left_gain
    mix[a:b, 1] += crop * right_gain


def make_thud(sr, rng, strength=1.0):
    dur = 0.38
    t = np.arange(0, int(dur * sr), dtype=np.float32) / sr
    env = np.exp(-t * 16.0)
    body = np.sin(2 * np.pi * 58.0 * t) * 0.85 + np.sin(2 * np.pi * 87.0 * t) * 0.32
    grit = rng.normal(0.0, 1.0, len(t)).astype(np.float32) * np.exp(-t * 52.0) * 0.22
    return ((body + grit) * env * 0.72 * strength).astype(np.float32)


def make_click(sr, rng, strength=1.0):
    dur = 0.14
    t = np.arange(0, int(dur * sr), dtype=np.float32) / sr
    env = np.exp(-t * 46.0)
    tone = np.sin(2 * np.pi * 940.0 * t) * 0.30 + np.sin(2 * np.pi * 1580.0 * t) * 0.16
    tick = rng.normal(0.0, 1.0, len(t)).astype(np.float32) * np.exp(-t * 78.0) * 0.26
    return ((tone + tick) * env * 0.60 * strength).astype(np.float32)


def make_chime(sr, rng, strength=1.0):
    dur = 0.85
    t = np.arange(0, int(dur * sr), dtype=np.float32) / sr
    env = (1.0 - np.exp(-t * 26.0)) * np.exp(-t * 4.2)
    tone = (np.sin(2 * np.pi * 660.0 * t) * 0.45 +
            np.sin(2 * np.pi * 990.0 * t) * 0.24 +
            np.sin(2 * np.pi * 1320.0 * t) * 0.10)
    return (tone * env * 0.52 * strength).astype(np.float32)


def make_whoosh(sr, rng, dur, strength=1.0):
    n = int(dur * sr)
    t = np.arange(0, n, dtype=np.float32) / sr
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    window = np.sin(np.pi * np.linspace(0.0, 1.0, n, dtype=np.float32)) ** 2
    low = np.cumsum(noise) / sr
    low -= low.mean()
    low /= max(1e-6, float(np.max(np.abs(low))))
    return (low * window * 0.30 * strength).astype(np.float32)


def make_ambience(sr, rng, duration, seed):
    n = int(round(duration * sr))
    t = np.arange(0, n, dtype=np.float32) / sr
    lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.09 * t + (seed % 7))
    pad = (np.sin(2 * np.pi * 110.0 * t) * 0.36 +
           np.sin(2 * np.pi * 164.81 * t) * 0.24 +
           np.sin(2 * np.pi * 220.0 * t) * 0.16 +
           np.sin(2 * np.pi * 277.18 * t) * 0.08)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    air = np.cumsum(noise) / sr
    air -= air.mean()
    air /= max(1e-6, float(np.max(np.abs(air))))
    return ((pad * lfo * 0.085 + air * 0.045) * 0.9).astype(np.float32)


def load_music(path, sr, duration):
    ffmpeg = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
    cp = subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(path), "-f", "f32le",
         "-ac", "2", "-ar", str(sr), "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if cp.returncode != 0:
        raise RuntimeError("Gagal membaca musik: %s" % path)
    data = np.frombuffer(cp.stdout, dtype="<f4").reshape(-1, 2)
    if data.size == 0:
        raise RuntimeError("Musik kosong: %s" % path)
    need = int(round(duration * sr))
    if len(data) < need:
        data = np.tile(data, (int(math.ceil(need / len(data))) + 1, 1))
    return data[:need].copy()


def build_audio(timeline, seed=1, gain=1.0, ambience=True, music=None,
                music_gain=0.22, speed=1):
    sr = cfg.AUDIO_SAMPLE_RATE
    speed = max(1, int(speed))
    duration = float(timeline["duration_s"]) / speed + 0.45
    n = int(round(duration * sr))
    buf = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(seed)

    if ambience:
        bed = make_ambience(sr, rng, duration, seed)
        buf[:, 0] += bed * 0.94
        buf[:, 1] += bed * 1.02

    for ev in timeline.get("events", []):
        t0 = float(ev["frame"]) / (float(timeline["fps"]) * speed)
        strength = float(ev.get("strength", 1.0))
        kind = ev.get("kind", "click")
        pan = float(rng.uniform(-0.45, 0.45))
        if kind == "thud":
            _stereo(buf, make_thud(sr, rng, strength), t0, sr, pan=pan)
        elif kind == "chime":
            _stereo(buf, make_chime(sr, rng, strength), t0, sr, pan=pan * 0.4)
        else:
            _stereo(buf, make_click(sr, rng, strength), t0, sr, pan=pan)

    for phase in timeline.get("phases", []):
        if phase["key"] == "foundation":
            continue
        t0 = float(phase["start_frame"]) / (float(timeline["fps"]) * speed)
        _stereo(buf, make_whoosh(sr, rng, 0.55, 0.55), max(0.0, t0 - 0.12), sr)

    if music:
        bed = load_music(music, sr, duration)
        win = max(1, int(sr * 0.12))
        env = np.sqrt(np.convolve(np.mean(buf ** 2, axis=1),
                                  np.ones(win, dtype=np.float32) / win, mode="same"))
        env_norm = env / (float(np.max(env)) + 1e-6)
        duck = (1.0 - 0.55 * np.clip(env_norm * 2.4, 0.0, 1.0)).astype(np.float32)
        buf += bed * float(music_gain) * duck[:, None]

    for i in range(2):
        ch = buf[:, i]
        fade_in = min(int(sr * 0.45), len(ch))
        fade_out = min(int(sr * 1.1), len(ch))
        ch[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
        ch[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    buf *= float(gain)
    peak = float(np.max(np.abs(buf))) or 1.0
    if peak > 0.95:
        buf *= 0.95 / peak
    buf = np.tanh(buf * 1.08).astype(np.float32)
    return buf, sr


def write_wav(path, buf, sr):
    pcm = np.clip(buf, -1.0, 1.0)
    left = (pcm[:, 0] * 32767.0).astype("<i2")
    right = (pcm[:, 1] * 32767.0).astype("<i2")
    interleaved = np.empty(left.size + right.size, dtype="<i2")
    interleaved[0::2] = left
    interleaved[1::2] = right
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())


def main():
    parser = argparse.ArgumentParser(description="Buat track SFX prosedural dari timeline")
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--gain", type=float, default=1.0)
    parser.add_argument("--no-ambience", action="store_true")
    parser.add_argument("--music")
    parser.add_argument("--music-gain", type=float, default=0.22)
    parser.add_argument("--speed", type=int, default=1)
    args = parser.parse_args()

    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    buf, sr = build_audio(timeline, seed=args.seed, gain=args.gain,
                          ambience=not args.no_ambience, music=args.music,
                          music_gain=args.music_gain, speed=args.speed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_wav(out, buf, sr)
    print("AUDIO_SFX_DONE", str(out), round(buf.shape[0] / sr, 3), "detik")


if __name__ == "__main__":
    main()
