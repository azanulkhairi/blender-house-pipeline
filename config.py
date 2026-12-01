"""Pusat konfigurasi pipeline diorama rumah 9:16."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"

WIDTH = 1080
HEIGHT = 1920
ASPECT = WIDTH / HEIGHT
LANDSCAPE_WIDTH = 1920
LANDSCAPE_HEIGHT = 1080


def set_orientation(landscape=False):
    global WIDTH, HEIGHT, ASPECT
    if landscape:
        WIDTH, HEIGHT = LANDSCAPE_WIDTH, LANDSCAPE_HEIGHT
    else:
        WIDTH, HEIGHT = 1080, 1920
    ASPECT = WIDTH / HEIGHT
FPS = 60
DEFAULT_SAMPLES = 64
QUICK_SAMPLES = 16
DEFAULT_SECONDS = 18.0
MAX_SECONDS_HARD_CAP = 600.0

PHASES = [
    {"key": "foundation", "seconds": 2.5, "label": "Pondasi & pulau mini"},
    {"key": "shell", "seconds": 4.0, "label": "Lantai & dinding cutaway"},
    {"key": "openings", "seconds": 3.5, "label": "Pintu, jendela, tangga"},
    {"key": "interior", "seconds": 4.5, "label": "Furnitur & pencahayaan hangat"},
    {"key": "night", "seconds": 3.5, "label": "Transisi siang ke senja/malam"},
]

STYLES = {
    "modern": {
        "palette": {
            "wood": (0.42, 0.27, 0.15, 1.0),
            "plaster": (0.88, 0.86, 0.81, 1.0),
            "concrete": (0.52, 0.53, 0.55, 1.0),
            "accent": (0.13, 0.34, 0.42, 1.0),
            "foliage": (0.16, 0.38, 0.20, 1.0),
            "lamp": (1.0, 0.68, 0.32, 1.0),
        },
        "roof": "flat",
        "floors": 2,
        "rooms": 3,
    },
    "scandi": {
        "palette": {
            "wood": (0.66, 0.48, 0.30, 1.0),
            "plaster": (0.95, 0.93, 0.88, 1.0),
            "concrete": (0.70, 0.69, 0.66, 1.0),
            "accent": (0.39, 0.52, 0.52, 1.0),
            "foliage": (0.24, 0.46, 0.29, 1.0),
            "lamp": (1.0, 0.74, 0.42, 1.0),
        },
        "roof": "flat",
        "floors": 2,
        "rooms": 3,
    },
    "tropical": {
        "palette": {
            "wood": (0.36, 0.22, 0.12, 1.0),
            "plaster": (0.82, 0.79, 0.68, 1.0),
            "concrete": (0.48, 0.49, 0.46, 1.0),
            "accent": (0.18, 0.42, 0.32, 1.0),
            "foliage": (0.12, 0.44, 0.18, 1.0),
            "lamp": (1.0, 0.62, 0.26, 1.0),
        },
        "roof": "gable",
        "floors": 1,
        "rooms": 2,
    },
    "minimal": {
        "palette": {
            "wood": (0.55, 0.42, 0.30, 1.0),
            "plaster": (0.92, 0.92, 0.90, 1.0),
            "concrete": (0.62, 0.63, 0.64, 1.0),
            "accent": (0.30, 0.33, 0.36, 1.0),
            "foliage": (0.28, 0.48, 0.32, 1.0),
            "lamp": (1.0, 0.78, 0.48, 1.0),
        },
        "roof": "flat",
        "floors": 1,
        "rooms": 2,
    },
    "classic": {
        "palette": {
            "wood": (0.29, 0.16, 0.09, 1.0),
            "plaster": (0.83, 0.77, 0.64, 1.0),
            "concrete": (0.58, 0.54, 0.48, 1.0),
            "accent": (0.40, 0.18, 0.16, 1.0),
            "foliage": (0.18, 0.36, 0.17, 1.0),
            "lamp": (1.0, 0.64, 0.28, 1.0),
        },
        "roof": "gable",
        "floors": 2,
        "rooms": 4,
    },
    "futuristic": {
        "palette": {
            "wood": (0.30, 0.36, 0.42, 1.0),
            "plaster": (0.91, 0.95, 0.98, 1.0),
            "concrete": (0.36, 0.42, 0.50, 1.0),
            "accent": (0.10, 0.72, 0.86, 1.0),
            "foliage": (0.16, 0.52, 0.46, 1.0),
            "lamp": (0.55, 0.92, 1.0, 1.0),
        },
        "roof": "flat",
        "floors": 3,
        "rooms": 6,
    },
    "industrial": {
        "palette": {
            "wood": (0.38, 0.28, 0.22, 1.0),
            "plaster": (0.62, 0.62, 0.60, 1.0),
            "concrete": (0.40, 0.42, 0.44, 1.0),
            "accent": (0.66, 0.34, 0.18, 1.0),
            "foliage": (0.22, 0.40, 0.24, 1.0),
            "lamp": (1.0, 0.72, 0.38, 1.0),
        },
        "roof": "flat",
        "floors": 2,
        "rooms": 5,
    },
}

DEFAULT_STYLE = "modern"
MODES = ("cutaway", "architect", "fullhouse", "concept")
DEFAULT_MODE = "cutaway"
CONCEPT_SECONDS = 90.0
ARCHITECT_STYLE = "scandi"
ARCHITECT_SECONDS = 26.0
FULLHOUSE_SECONDS = 178.0
FULLHOUSE_REELS_SECONDS = 20.0
FULLHOUSE_PHASES = [
    {"key": "foundation", "seconds": 18.0, "label": "Pondasi & lahan"},
    {"key": "structure", "seconds": 26.0, "label": "Dinding & struktur"},
    {"key": "shell", "seconds": 24.0, "label": "Atap, balkon, terasa"},
    {"key": "openings", "seconds": 22.0, "label": "Jendela, pintu, tangga"},
    {"key": "interior", "seconds": 30.0, "label": "Furnitur & pencahayaan"},
    {"key": "landscape", "seconds": 12.0, "label": "Taman & finishing"},
    {"key": "reveal", "seconds": 8.0, "label": "Dinding depan terpasang"},
    {"key": "exterior", "seconds": 18.0, "label": "Eksterior 360 derajat"},
    {"key": "tour", "seconds": 30.0, "label": "Tur ruangan satu per satu"},
    {"key": "finale", "seconds": 10.0, "label": "Transisi malam"},
]
FULLHOUSE_REELS_PHASES = FULLHOUSE_PHASES[:7]
FULLHOUSE_FAST_SECONDS = 65.0
FULLHOUSE_FAST_PHASES = [
    {"key": "foundation", "seconds": 2.57, "label": "Pondasi & lahan"},
    {"key": "structure", "seconds": 3.71, "label": "Dinding & struktur"},
    {"key": "shell", "seconds": 3.43, "label": "Atap, balkon, terasa"},
    {"key": "openings", "seconds": 3.14, "label": "Jendela, pintu, tangga"},
    {"key": "interior", "seconds": 4.29, "label": "Furnitur & pencahayaan"},
    {"key": "landscape", "seconds": 1.71, "label": "Taman & finishing"},
    {"key": "reveal", "seconds": 1.15, "label": "Dinding depan terpasang"},
    {"key": "exterior", "seconds": 14.0, "label": "Eksterior siang ke sore"},
    {"key": "tour", "seconds": 19.0, "label": "Tur ruangan"},
    {"key": "finale", "seconds": 12.0, "label": "Malam dari luar"},
]
ARCHITECT_PHASES = [
    {"key": "exterior", "seconds": 9.0, "label": "Eksterior 360 derajat, semua sisi"},
    {"key": "interior", "seconds": 14.0, "label": "Tur ruangan satu per satu"},
    {"key": "finale", "seconds": 3.0, "label": "Tampilan malam dari luar"},
]

AUDIO_SAMPLE_RATE = 44100
AUDIO_CHANNELS = 2
LOUDNESS_TARGET_LUFS = -16.0
LOUDNESS_TRUE_PEAK = -1.5
LOUDNESS_LRA = 11.0

VIDEO_CRF = 19
VIDEO_PRESET = "medium"
AUDIO_BITRATE = "192k"

ORBIT_MIN_DEG = -52.0
ORBIT_MAX_DEG = 52.0
CAMERA_FOCAL_MM = 35.0
CAMERA_SENSOR_HEIGHT = 24.0
CAMERA_MARGIN = 1.32
CAMERA_TARGET_Z = 2.5


def style_config(style):
    return STYLES.get(style, STYLES[DEFAULT_STYLE])


def phase_table(seconds=None, fps=FPS):
    total = float(seconds or DEFAULT_SECONDS)
    src = sum(p["seconds"] for p in PHASES)
    scale = total / src
    cursor = 0.0
    table = []
    for phase in PHASES:
        dur = phase["seconds"] * scale
        table.append({
            "key": phase["key"],
            "label": phase["label"],
            "start_s": cursor,
            "end_s": cursor + dur,
            "start_frame": int(round(cursor * fps)),
            "end_frame": int(round((cursor + dur) * fps)),
        })
        cursor += dur
    table[-1]["end_frame"] = int(round(total * fps))
    return table


def total_frames(seconds=None, fps=FPS):
    return max(1, int(round(float(seconds or DEFAULT_SECONDS) * fps)))


def fullhouse_fast_schedule(seconds=None, fps=FPS):
    total = float(seconds or FULLHOUSE_FAST_SECONDS)
    scale = total / sum(p["seconds"] for p in FULLHOUSE_FAST_PHASES)
    cursor = 0.0
    table = []
    for phase in FULLHOUSE_FAST_PHASES:
        dur = phase["seconds"] * scale
        table.append({
            "key": phase["key"],
            "label": phase["label"],
            "start_s": cursor,
            "end_s": cursor + dur,
            "start_frame": int(round(cursor * fps)),
            "end_frame": int(round((cursor + dur) * fps)),
        })
        cursor += dur
    table[-1]["end_frame"] = int(round(total * fps))
    return table


def fullhouse_schedule(seconds=None, fps=FPS):
    total = float(seconds or FULLHOUSE_SECONDS)
    source = FULLHOUSE_PHASES if total > 24.0 else FULLHOUSE_REELS_PHASES
    src = sum(p["seconds"] for p in source)
    scale = total / src
    cursor = 0.0
    table = []
    for phase in source:
        dur = phase["seconds"] * scale
        table.append({
            "key": phase["key"],
            "label": phase["label"],
            "start_s": cursor,
            "end_s": cursor + dur,
            "start_frame": int(round(cursor * fps)),
            "end_frame": int(round((cursor + dur) * fps)),
        })
        cursor += dur
    table[-1]["end_frame"] = int(round(total * fps))
    return table


def concept_schedule(seconds=None, fps=FPS):
    return fullhouse_schedule(seconds or CONCEPT_SECONDS, fps)


def architect_schedule(seconds=None, fps=FPS):
    total = float(seconds or ARCHITECT_SECONDS)
    src = sum(p["seconds"] for p in ARCHITECT_PHASES)
    scale = total / src
    cursor = 0.0
    table = []
    for phase in ARCHITECT_PHASES:
        dur = phase["seconds"] * scale
        table.append({
            "key": phase["key"],
            "label": phase["label"],
            "start_s": cursor,
            "end_s": cursor + dur,
            "start_frame": int(round(cursor * fps)),
            "end_frame": int(round((cursor + dur) * fps)),
        })
        cursor += dur
    table[-1]["end_frame"] = int(round(total * fps))
    return table
