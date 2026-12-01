"""Finalisasi MP4 H.264/yuv420p 1080x1920 + loudnorm + metadata.json."""

import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config as cfg


def find_binary(explicit, env_name, default):
    path = explicit or os.environ.get(env_name) or shutil.which(default)
    if not path:
        raise RuntimeError("Tidak menemukan %s. Pasang ffmpeg atau set %s." % (default, env_name))
    return path


def run(cmd, capture=False):
    cp = subprocess.run(cmd, check=False, text=True, encoding="utf-8", errors="replace",
                        stdout=subprocess.PIPE if capture else None,
                        stderr=subprocess.PIPE if capture else None)
    if cp.returncode != 0:
        detail = (cp.stderr or cp.stdout or "").strip()[-2000:]
        raise RuntimeError("Perintah gagal (%d): %s\n%s" % (cp.returncode, cmd[0], detail))
    return cp


def probe(ffprobe, path):
    cp = run([ffprobe, "-v", "error", "-select_streams", "v:0",
              "-show_entries", "stream=width,height,codec_name,r_frame_rate,pix_fmt",
              "-show_entries", "format=duration",
              "-of", "json", str(path)], capture=True)
    return json.loads(cp.stdout)


def write_metadata(path, timeline, design, out_path, probe_info, cinematic=False,
                   speed=1, music=None, out_fps=0):
    seed = timeline["seed"]
    style = timeline["style"]
    dur = float(timeline["duration_s"]) / max(1, int(speed))
    mode = timeline.get("mode", "cutaway")
    brief = timeline.get("brief") or {}
    room_count = design.get("room_count", design.get("rooms", 0))
    if not isinstance(room_count, int):
        room_count = len(room_count)
    orient = "16:9" if cfg.WIDTH > cfg.HEIGHT else "9:16"
    if mode == "concept" and brief:
        concept = brief.get("concept", style.title())
        specs = []
        if brief.get("area_m2"):
            specs.append("%d m2" % int(brief["area_m2"]))
        if brief.get("bedrooms"):
            specs.append("%d kamar tidur" % int(brief["bedrooms"]))
        if brief.get("bathrooms"):
            specs.append("%d kamar mandi" % int(brief["bathrooms"]))
        specs.append("%d lantai" % int(brief.get("floors") or design.get("floors", 2)))
        title = brief.get("title") or "Rumah %s | %s #%d" % (concept, ", ".join(specs), seed)
        desc_lines = [
            brief.get("description") or "Tur lengkap rumah konsep %s dari pondasi hingga jadi." % concept,
            "Spesifikasi: %s." % ", ".join(specs),
            "Pembangunan bertahap, eksterior 360 derajat, lalu tur ruangan satu per satu.",
            "Video %s 1080p, tanpa watermark. Dibuat otomatis dengan Blender Python + FFmpeg." % orient,
        ]
        tags = list(brief.get("tags") or ["rumah", concept, "arsitektur", "youtube", orient.replace(":", "")])
    elif mode == "fullhouse":
        title = "Dari Pondasi ke Rumah Jadi | Full House Tour %s #%d" % (orient, seed)
        desc_lines = [
            "Dokumenter pembangunan rumah tinggal dua lantai bergaya Skandinavia.",
            "Dari pondasi, dinding, atap, furnitur, sampai rumah jadi lalu tur 7 ruangan.",
            "Seed: %d | %d lantai | %d ruang | %d objek." % (
                seed, design.get("floors", 2), room_count, design.get("object_count", 0)),
            "Dibuat otomatis dengan Blender Python + FFmpeg.",
        ]
    elif mode == "architect":
        title = "Rumah Skandinavia 2 Lantai | Tur Arsitektur %s #%d" % (orient, seed)
        desc_lines = [
            "Tur arsitektur rumah tinggal dua lantai bergaya Skandinavia.",
            "Eksterior 360 derajat, lalu masuk satu per satu ke setiap ruangan.",
            "Seed: %d | %d lantai | %d ruang | %d objek." % (
                seed, design.get("floors", 2), room_count, design.get("object_count", 0)),
            "Dibuat otomatis dengan Blender Python + FFmpeg.",
        ]
    else:
        prefix = "Timelapse " if speed > 1 else ""
        title = "%sMembangun Rumah Cutaway %s | Diorama %s #%d" % (
            prefix, style.title(), orient, seed)
        desc_lines = [
            "Proses pembangunan diorama rumah cutaway bergaya %s dari nol." % style,
            "Pondasi, dinding, pintu, furnitur, lalu transisi siang ke malam.",
            "Seed: %d | %d lantai | %d ruang | %d elemen." % (
                seed, design.get("floors", 0), room_count,
                design.get("construction_events", 0)),
            "Dibuat otomatis dengan Blender Python + FFmpeg.",
        ]
    description = "\n".join(desc_lines)
    tags = ["blender", "bpy", "diorama", "cutaway", "rumah", "shorts", "reels",
            "architecture", style]

    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pipeline": "blender_house_pipeline",
        "version": "1.2.0",
        "mode": mode,
        "seed": seed,
        "style": style,
        "brief": brief,
        "duration_s": round(dur, 3),
        "fps": int(out_fps or int(timeline["fps"]) * max(1, int(speed))),
        "resolution": {"width": cfg.WIDTH, "height": cfg.HEIGHT, "aspect": orient},
        "timelapse": {"enabled": speed > 1, "speed_factor": max(1, int(speed))},
        "output_file": out_path.name,
        "video": {
            "codec": probe_info.get("streams", [{}])[0].get("codec_name", "h264"),
            "pixel_format": probe_info.get("streams", [{}])[0].get("pix_fmt", "yuv420p"),
            "frame_rate": probe_info.get("streams", [{}])[0].get("r_frame_rate", str(timeline["fps"])),
            "crf": cfg.VIDEO_CRF,
            "cinematic_grade": bool(cinematic),
            "watermark": False,
        },
        "audio": {
            "codec": "aac",
            "bitrate": cfg.AUDIO_BITRATE,
            "sample_rate": cfg.AUDIO_SAMPLE_RATE,
            "loudness_target_lufs": cfg.LOUDNESS_TARGET_LUFS,
            "true_peak_dbtp": cfg.LOUDNESS_TRUE_PEAK,
            "lra": cfg.LOUDNESS_LRA,
            "source": "numpy procedural SFX (thud/click/chime/ambience)",
            "music": {
                "enabled": bool(music),
                "file": Path(music).name if music else None,
            },
        },
        "design": design,
        "plan_summary": design.get("plan_summary"),
        "artifacts": {},
        "construction": {
            "phases": [{"key": p["key"], "label": p["label"],
                        "start_s": round(p["start_s"], 2), "end_s": round(p["end_s"], 2)}
                       for p in timeline.get("phases", [])],
            "event_count": len(timeline.get("events", [])),
        },
        "camera": timeline.get("camera", {}),
        "render_quality": timeline.get("render_quality", {}),
        "platform_drafts": {
            "youtube_shorts": {
                "title": title,
                "description": description + "\n\n" + " ".join("#" + t.strip().replace(" ", "") for t in tags),
                "tags": tags,
            },
            "facebook_reels": {
                "title": title,
                "description": description,
                "hashtags": tags,
            },
        },
    }
    project_dir = Path(out_path).parent
    for name in ("plan_sheet.svg", "schedule.csv", "design.json", "timeline.json"):
        artifact = project_dir / name
        if artifact.exists():
            meta["artifacts"][name] = artifact.name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def finalize(args):
    ffmpeg = find_binary(args.ffmpeg, "FFMPEG_BIN", "ffmpeg")
    ffprobe = find_binary(args.ffprobe, "FFPROBE_BIN", "ffprobe")
    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    design = json.loads(Path(args.design).read_text(encoding="utf-8")) if Path(args.design).exists() else timeline.get("design", {})

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    frames_pattern = str(Path(args.frames_dir) / "frame_%04d.png")
    speed = max(1, int(args.speed))
    fps = int(args.fps or int(timeline["fps"]) * speed)
    source_fps = int(args.source_fps or timeline["fps"])
    loud = ("loudnorm=I=%.1f:TP=%.1f:LRA=%.1f" %
            (cfg.LOUDNESS_TARGET_LUFS, cfg.LOUDNESS_TRUE_PEAK, cfg.LOUDNESS_LRA))
    grade = "scale=%d:%d:flags=lanczos,format=yuv420p" % (cfg.WIDTH, cfg.HEIGHT)
    if args.cinematic:
        grade += ",eq=contrast=1.08:saturation=1.12:brightness=-0.01,vignette=PI/6,unsharp=5:5:0.35"
    vf = grade + (",setpts=PTS/%d" % speed if speed > 1 else "") + ",fps=%d" % fps
    final_dur = float(timeline["duration_s"]) / speed
    afilter = "[1:a]%s,aresample=%d,atrim=0:%.3f,asetpts=PTS-STARTPTS[a]" % (
        loud, cfg.AUDIO_SAMPLE_RATE, final_dur)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(source_fps), "-start_number", "1", "-i", frames_pattern,
        "-i", str(args.audio),
        "-filter_complex", afilter,
        "-map", "0:v:0", "-map", "[a]",
        "-vf", vf,
        "-c:v", "libx264", "-preset", cfg.VIDEO_PRESET, "-crf", str(args.crf),
        "-r", str(fps), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", cfg.AUDIO_BITRATE, "-ar", str(cfg.AUDIO_SAMPLE_RATE),
        "-movflags", "+faststart", "-shortest", str(out),
    ]
    run(cmd)
    info = probe(ffprobe, out)
    write_metadata(Path(args.metadata), timeline, design, out, info,
                   cinematic=args.cinematic, speed=speed, music=args.music, out_fps=fps)
    print("VIDEO_FINALIZED", str(out))
    return out


def main():
    parser = argparse.ArgumentParser(description="Gabungkan frame + audio ke MP4 final")
    parser.add_argument("--frames-dir", required=True)
    parser.add_argument("--audio", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--design")
    parser.add_argument("--metadata")
    parser.add_argument("--fps", type=int, default=0)
    parser.add_argument("--crf", type=int, default=cfg.VIDEO_CRF)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    parser.add_argument("--cinematic", action="store_true", help="grading sinematik + vignette halus")
    parser.add_argument("--landscape", action="store_true")
    parser.add_argument("--source-fps", type=int, default=0)
    parser.add_argument("--speed", type=int, default=1)
    parser.add_argument("--music")
    args = parser.parse_args()
    cfg.set_orientation(args.landscape)
    if not args.design:
        args.design = str(Path(args.timeline).with_name("design.json"))
    if not args.metadata:
        args.metadata = str(Path(args.out).with_name("metadata.json"))
    finalize(args)


if __name__ == "__main__":
    main()
