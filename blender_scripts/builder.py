"""Entry point dipanggil oleh: blender --background --python builder.py -- <opsi>."""

import argparse
import json
import os
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
for path in (str(SCRIPTS), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

import config as cfg
from architect_camera import setup_architect_camera, setup_architect_lighting
from architect_house import ArchitectHouse
from camera_lighting import setup_camera, setup_lighting
from concept_camera import setup_concept_camera
from concept_house import ConceptHouse
from fullhouse_camera import setup_fullhouse_camera, setup_fullhouse_lighting
from house_generator import HouseBuilder
from render_quality import configure_quality


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Bangun dan render diorama rumah cutaway")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--style", default=None, choices=sorted(cfg.STYLES))
    parser.add_argument("--mode", default=cfg.DEFAULT_MODE, choices=list(cfg.MODES))
    parser.add_argument("--samples", type=int, default=cfg.DEFAULT_SAMPLES)
    parser.add_argument("--fps", type=int, default=cfg.FPS)
    parser.add_argument("--seconds", type=float, default=cfg.DEFAULT_SECONDS)
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
    parser.add_argument("--landscape", action="store_true")
    parser.add_argument("--fast", action="store_true", help="fullhouse versi cepat ±65 detik")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--spec", default=None, help="JSON spec konsep (path atau inline JSON)")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--save-blend", action="store_true",
                        help="simpan scene.blend untuk render ulang/still")
    return parser.parse_args(argv)


def configure_scene(args, seconds=None):
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = cfg.total_frames(seconds or args.seconds, args.fps)
    scene.render.fps = args.fps
    scene.render.fps_base = 1.0
    scene.render.resolution_x = int(round(cfg.WIDTH * args.scale))
    scene.render.resolution_y = int(round(cfg.HEIGHT * args.scale))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    try:
        scene.render.use_persistent_data = True
    except AttributeError:
        pass

    if args.engine == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = max(4, args.samples)
        scene.cycles.use_denoising = True
        try:
            scene.cycles.use_adaptive_sampling = True
        except AttributeError:
            pass
    else:
        available = set()
        try:
            available = {item.identifier for item in
                         scene.render.bl_rna.properties["engine"].enum_items}
        except (AttributeError, KeyError, TypeError):
            pass
        preferred = ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"] if bpy.app.version < (4, 2, 0) \
            else ["BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"]
        engine = next((name for name in preferred if name in available), None)
        if engine is None:
            engine = next((name for name in preferred if "EEVEE" in name), "BLENDER_EEVEE")
        scene.render.engine = engine
        eevee = getattr(scene, "eevee", None)
        if eevee is not None:
            for attr in ("taa_render_samples", "taa_samples"):
                if hasattr(eevee, attr):
                    setattr(eevee, attr, max(8, args.samples))
            quality = {
                "use_gtao": True,
                "use_raytracing": True,
                "use_shadows": True,
                "use_soft_shadows": True,
                "use_ssr": True,
                "use_ssr_refraction": True,
                "use_volumetric_lights": True,
            }
            for attr, value in quality.items():
                if hasattr(eevee, attr):
                    try:
                        setattr(eevee, attr, value)
                    except (AttributeError, TypeError):
                        pass
            for attr, value in (("shadow_pool_size", 4096),
                                ("shadow_resolution_scale", 1.0),
                                ("shadow_ray_count", 2),
                                ("fast_gi_ray_count", 2)):
                if hasattr(eevee, attr):
                    try:
                        setattr(eevee, attr, value)
                    except (AttributeError, TypeError):
                        pass
            opts = getattr(eevee, "ray_tracing_options", None)
            if opts is not None:
                for attr, value in (("use_denoise", True), ("resolution_scale", "1"),
                                    ("screen_trace_quality", 0.5)):
                    if hasattr(opts, attr):
                        try:
                            setattr(opts, attr, value)
                        except (AttributeError, TypeError):
                            pass

    view = scene.view_settings
    try:
        view.view_transform = "AgX"
    except TypeError:
        try:
            view.view_transform = "Filmic"
        except TypeError:
            pass
    try:
        view.look = "AgX - Medium High Contrast"
    except TypeError:
        try:
            view.look = "Medium High Contrast"
        except TypeError:
            pass
    return scene


def write_json(path, payload):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def load_spec(raw):
    if not raw:
        return None
    text = str(raw)
    path = Path(text)
    if len(text) < 4096 and path.exists():
        text = path.read_text(encoding="utf-8")
    return json.loads(text)


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    args = parse_args(argv)
    cfg.set_orientation(args.landscape)

    style_name = args.style or (cfg.ARCHITECT_STYLE if args.mode in ("architect", "fullhouse") else cfg.DEFAULT_STYLE)
    if args.mode == "concept":
        style_name = args.style or style_name
    spec = load_spec(args.spec)
    style_cfg = dict(cfg.STYLES[style_name])
    style_cfg["_style_name"] = style_name
    seconds = args.seconds
    if args.mode == "architect":
        phases = cfg.architect_schedule(seconds, args.fps)
    elif args.mode == "concept":
        phases = cfg.concept_schedule(seconds, args.fps)
    elif args.mode == "fullhouse":
        phases = cfg.fullhouse_fast_schedule(seconds, args.fps) if args.fast \
            else cfg.fullhouse_schedule(seconds, args.fps)
    else:
        phases = cfg.phase_table(seconds, args.fps)
    scene = configure_scene(args, seconds)

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    if args.mode == "concept":
        if spec is None:
            spec = {"concept": style_name, "style": style_name}
        house = ConceptHouse(args.seed, style_cfg, args.fps, spec)
        base_events, design, rooms = house.build_all()
        design["rooms"] = rooms
        events = house.animate_construction(phases, args.fps)
        cam, cam_info, cam_events = setup_concept_camera(scene, house, phases)
        setup_fullhouse_lighting(scene, house, phases, house.mats)
        events = events + cam_events
    elif args.mode in ("architect", "fullhouse"):
        house = ArchitectHouse(args.seed, style_cfg, args.fps)
        base_events, design, rooms = house.build_all()
        design["rooms"] = rooms
        if args.mode == "fullhouse":
            events = house.animate_construction(phases, args.fps)
            cam, cam_info, cam_events = setup_fullhouse_camera(scene, house, phases)
            setup_fullhouse_lighting(scene, house, phases, house.mats)
        else:
            events = base_events
            cam, cam_info, cam_events = setup_architect_camera(scene, house, phases)
            setup_architect_lighting(scene, house, phases, house.mats)
        events = events + cam_events
    else:
        house = HouseBuilder(args.seed, style_cfg, args.fps, phases)
        events, design = house.build_all()
        cam, cam_info = setup_camera(scene, house, phases)
        setup_lighting(scene, house, phases, house.mats)

    quality = configure_quality(scene, house, phases)

    outdir = Path(args.outdir).resolve()
    frames_dir = outdir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    timeline = {
        "seed": args.seed,
        "mode": args.mode,
        "style": style_name,
        "fps": args.fps,
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "target_width": cfg.WIDTH,
        "target_height": cfg.HEIGHT,
        "total_frames": scene.frame_end,
        "duration_s": round(scene.frame_end / float(args.fps), 4),
        "scale": args.scale,
        "phases": phases,
        "events": sorted(events, key=lambda e: e["frame"]),
        "camera": cam_info,
        "render_quality": quality,
        "design": design,
        "brief": spec,
    }
    write_json(outdir / "timeline.json", timeline)
    write_json(outdir / "design.json", design)
    if args.save_blend:
        try:
            bpy.ops.wm.save_as_mainfile(filepath=str(outdir / "scene.blend"))
        except (RuntimeError, AttributeError):
            pass

    if not args.no_render:
        scene.render.filepath = os.path.join(str(frames_dir), "frame_")
        bpy.ops.render.render(animation=True)
    print("PIPELINE_BUILD_DONE", str(outdir))


if __name__ == "__main__":
    main()
