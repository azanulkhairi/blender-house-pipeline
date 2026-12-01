"""Orchestrator CLI: blender build -> numpy SFX -> ffmpeg finalize."""

import argparse
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import config as cfg

ROOT = Path(__file__).resolve().parent
DEFAULT_MUSIC = ROOT / "Communicator - Reed Mathis.mp3"
BUILDER = ROOT / "blender_scripts" / "builder.py"
MIXER = ROOT / "audio" / "build_sfx_mixer.py"
FINALIZER = ROOT / "exporter" / "finalize_video.py"
PLANNER = ROOT / "exporter" / "plan_sheet.py"


def log(msg):
    print("[house-pipeline] " + str(msg), flush=True)


def find_blender(explicit=None, dry_run=False):
    candidates = [explicit, os.environ.get("BLENDER_BIN"), shutil.which("blender")]
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    patterns = [
        "C:/Program Files/Blender Foundation/Blender */blender.exe",
        "C:/Program Files/Blender Foundation/Blender */blender-launcher.exe",
        "/usr/bin/blender", "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ]
    if local_appdata:
        patterns.append(str(Path(local_appdata) / "Programs" / "Blender" / "Blender *" / "blender.exe"))
    patterns.append("C:/Users/*/AppData/Local/Programs/Blender/Blender */blender.exe")
    for pat in patterns:
        candidates.extend(sorted(glob.glob(pat), reverse=True))
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(cand)
    if dry_run:
        return "blender"
    raise RuntimeError(
        "Blender tidak ditemukan. Pasang Blender 3.5+ lalu gunakan "
        "--blender \"path\\ke\\blender.exe\" atau set BLENDER_BIN."
    )


def load_spec(raw):
    if not raw:
        return None
    text = str(raw)
    path = Path(text)
    if len(text) < 4096 and path.exists():
        text = path.read_text(encoding="utf-8")
    return json.loads(text)


def child_env():
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
    return env


def run_cmd(cmd, env=None, dry_run=False):
    pretty = subprocess.list2cmdline([str(c) for c in cmd])
    if dry_run:
        log("DRY-RUN: " + pretty)
        return
    log("RUN: " + pretty)
    cp = subprocess.run([str(c) for c in cmd], cwd=str(ROOT), env=env or child_env(),
                        check=False, text=True, encoding="utf-8", errors="replace")
    if cp.returncode != 0:
        raise RuntimeError("Gagal menjalankan: %s (kode %d)" % (cmd[0], cp.returncode))


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Auto-pipeline diorama rumah cutaway 9:16 (Blender + numpy + ffmpeg)")
    p.add_argument("--seed", type=int, default=None, help="seed acak; default: acak")
    p.add_argument("--style", default=None, choices=sorted(cfg.STYLES))
    p.add_argument("--mode", default=cfg.DEFAULT_MODE, choices=list(cfg.MODES),
                   help="cutaway = konstruksi bertahap; architect = tur rumah full")
    p.add_argument("--batch", type=int, default=1, help="jumlah variasi")
    p.add_argument("--samples", type=int, default=None, help="EEVEE/Cycles samples")
    p.add_argument("--fps", type=int, default=cfg.FPS, help="fps output")
    p.add_argument("--render-fps", type=int, default=None,
                   help="fps render source (misal 30 untuk long video, di-upsample ke --fps)")
    p.add_argument("--seconds", type=float, default=None, help="durasi video")
    p.add_argument("--max-seconds", type=float, default=None, help="batas atas durasi")
    p.add_argument("--keep-frames", action="store_true", help="simpan frame PNG")
    p.add_argument("--cinematic", action="store_true", help="grading warna + vignette sinematik")
    p.add_argument("--landscape", action="store_true", help="output 1920x1080 (default 1080x1920)")
    p.add_argument("--timelapse", type=int, default=1,
                   help="faktor percepatan timelapse, misal 6 = 6x lebih cepat")
    p.add_argument("--music", default=None, help="path musik (default: tidak ada musik)")
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--reels", action="store_true",
                   help="preset fullhouse 20 detik, 9:16, tanpa musik")
    p.add_argument("--fast", action="store_true",
                   help="fullhouse: konstruksi secepat Reels + tur + exterior, ±65 detik")
    p.add_argument("--quick", action="store_true", help="mode cepat: samples 16, scale 0.5, <=10 detik")
    p.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
    p.add_argument("--scale", type=float, default=None, help="skala render (1.0 = 1080x1920)")
    p.add_argument("--spec", default=None, help="path atau inline JSON spec konsep")
    p.add_argument("--label", default=None, help="label nama folder hasil")
    p.add_argument("--no-plans", action="store_true",
                   help="jangan buat lembar presentasi SVG/CSV untuk mode concept")
    p.add_argument("--save-blend", action="store_true",
                   help="simpan scene.blend agar bisa dirender ulang / ambil still")
    p.add_argument("--out", default=str(cfg.OUTPUT_DIR))
    p.add_argument("--blender", default=None)
    p.add_argument("--ffmpeg", default=None)
    p.add_argument("--dry-run", action="store_true", help="hanya cetak perintah")
    return p.parse_args(argv)


def resolve(args):
    seed = args.seed if args.seed is not None else random.randint(1, 999999)
    samples = args.samples or (cfg.QUICK_SAMPLES if args.quick else cfg.DEFAULT_SAMPLES)
    defaults = {"architect": cfg.ARCHITECT_SECONDS, "fullhouse": cfg.FULLHOUSE_SECONDS,
                "concept": cfg.CONCEPT_SECONDS}
    default_seconds = defaults.get(args.mode, cfg.DEFAULT_SECONDS)
    if args.fast and args.mode == "fullhouse":
        default_seconds = cfg.FULLHOUSE_FAST_SECONDS
    seconds = args.seconds if args.seconds is not None else default_seconds
    if args.quick and args.seconds is None:
        seconds = min(seconds, 10.0)
    if args.max_seconds is not None:
        seconds = min(seconds, args.max_seconds)
    seconds = max(1.0, min(seconds, cfg.MAX_SECONDS_HARD_CAP))
    scale = args.scale if args.scale is not None else (0.5 if args.quick else 1.0)
    return seed, samples, seconds, scale


def run_variation(args, blender, seed, samples, seconds, scale, index, spec=None):
    brief = spec or {}
    style_name = args.style or brief.get("style") or (
        cfg.ARCHITECT_STYLE if args.mode in ("architect", "fullhouse") else cfg.DEFAULT_STYLE)
    speed = max(1, int(args.timelapse))
    render_fps = int(args.render_fps) if args.render_fps else (
        max(4, int(args.fps // speed)) if speed > 1 else int(args.fps))
    music_path = None if args.no_music else args.music
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    orient = "wide" if args.landscape else "tall"
    suffix = "_tl%d" % speed if speed > 1 else ""
    label = args.label or brief.get("concept") or style_name
    tag = re.sub(r"[^a-z0-9]+", "_", str(label).lower()).strip("_") or style_name
    name = "%s_%s_%s_s%d_%s%s_%02d" % (args.mode, tag, orient, seed, stamp, suffix, index + 1)
    project = Path(args.out).resolve() / name
    frames_dir = project / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    timeline = project / "timeline.json"
    design = project / "design.json"
    audio = project / "audio.wav"
    video = project / "video.mp4"
    meta = project / "metadata.json"

    blender_cmd = [
        blender, "--background", "--factory-startup", "--python", str(BUILDER), "--",
        "--seed", str(seed), "--style", style_name, "--mode", args.mode,
        "--samples", str(samples), "--fps", str(render_fps),
        "--seconds", str(seconds), "--outdir", str(project),
        "--engine", args.engine, "--scale", str(scale),
    ]
    if args.landscape:
        blender_cmd += ["--landscape"]
    if args.fast:
        blender_cmd += ["--fast"]
    if spec:
        blender_cmd += ["--spec", json.dumps(spec, ensure_ascii=True)]
    if args.save_blend:
        blender_cmd += ["--save-blend"]
    run_cmd(blender_cmd, dry_run=args.dry_run)

    if not args.dry_run:
        for required in (timeline, design):
            if not required.exists():
                raise RuntimeError("Blender tidak menulis %s" % required.name)
        frame_files = list(frames_dir.glob("frame_*.png"))
        if not frame_files:
            raise RuntimeError("Tidak ada frame PNG di %s" % frames_dir)

    sheet = project / "plan_sheet.svg"
    schedule_csv = project / "schedule.csv"
    if args.mode == "concept" and not args.no_plans:
        sheet_title = brief.get("concept") or brief.get("title") or style_name.title()
        plan_cmd = [sys.executable, str(PLANNER), "--design", str(design),
                    "--out", str(sheet), "--csv", str(schedule_csv),
                    "--title", str(sheet_title)]
        run_cmd(plan_cmd, dry_run=args.dry_run)

    mix_cmd = [sys.executable, str(MIXER), "--timeline", str(timeline),
               "--out", str(audio), "--seed", str(seed), "--speed", str(speed)]
    if music_path:
        mix_cmd += ["--music", music_path]
    run_cmd(mix_cmd, dry_run=args.dry_run)

    final_cmd = [
        sys.executable, str(FINALIZER),
        "--frames-dir", str(frames_dir), "--audio", str(audio),
        "--out", str(video), "--timeline", str(timeline),
        "--design", str(design),         "--metadata", str(meta),
        "--fps", str(args.fps), "--source-fps", str(render_fps),
        "--speed", str(speed),
    ]
    if args.ffmpeg:
        final_cmd += ["--ffmpeg", args.ffmpeg]
    if args.cinematic:
        final_cmd += ["--cinematic"]
    if args.landscape:
        final_cmd += ["--landscape"]
    if music_path:
        final_cmd += ["--music", music_path]
    run_cmd(final_cmd, dry_run=args.dry_run)

    if args.keep_frames is False and not args.dry_run:
        shutil.rmtree(frames_dir, ignore_errors=True)
    result = {"project": str(project), "video": str(video), "metadata": str(meta),
              "seed": seed, "style": style_name, "mode": args.mode}
    if args.mode == "concept" and not args.no_plans:
        result["plan_sheet"] = str(sheet)
        result["schedule"] = str(schedule_csv)
    return result


def main(argv=None):
    args = parse_args(argv)
    if args.reels:
        args.mode = "fullhouse"
        args.landscape = False
        if args.seconds is None:
            args.seconds = cfg.FULLHOUSE_REELS_SECONDS
    seed, samples, seconds, scale = resolve(args)
    blender = find_blender(args.blender, args.dry_run)
    spec = load_spec(args.spec)
    brief = spec or {}
    style_name = args.style or brief.get("style") or (
        cfg.ARCHITECT_STYLE if args.mode in ("architect", "fullhouse") else cfg.DEFAULT_STYLE)
    log("mode=%s seed=%d style=%s konsep=%s orient=%s tl=%dx music=%s batch=%d samples=%d fps=%d durasi=%.2fs scale=%.2f" %
        (args.mode, seed, style_name, brief.get("concept", "-"),
         "16:9" if args.landscape else "9:16",
         max(1, args.timelapse), bool(args.music) and not args.no_music,
         args.batch, samples, args.fps, seconds, scale))
    results = []
    for i in range(max(1, args.batch)):
        results.append(run_variation(args, blender, seed + i, samples, seconds, scale, i, spec))
    log("SELESAI: %d variasi" % len(results))
    for r in results:
        log("  " + r["video"])


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print("[house-pipeline] ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
