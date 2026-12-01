# Blender 3D Architectural House Auto-Pipeline

Pipeline otomatis membuat video presentasi arsitektur 3D: proses pembangunan,
eksterior 360°, dan tur ruangan bergaya arsitek profesional. Semua model, material,
pencahayaan, kamera, dan audio dibuat prosedural (tanpa aset eksternal), lalu
dirender ke MP4 tanpa watermark lengkap dengan `metadata.json` dan lembar denah.

Mode `concept` adalah jalur "arsitek": denah parametrik dengan zoning, master suite
walk-in + kamar mandi dalam, bukaan open-plan, struktur dan fasad, carport/gerbang,
kolam, serta pencahayaan siang alami lewat jendela.

## Kebutuhan

- Blender 3.5+ (diuji di 5.3.0). Pastikan `blender.exe` ada di PATH, atau set
  `$env:BLENDER_BIN`, atau pakai `--blender`. Di mesin ini Blender portable ada di:
  `C:\Users\USER\AppData\Local\Programs\Blender\blender-5.3.0-windows-x64\blender.exe`
  (cara pasang tanpa admin: unduh zip portable Blender, lalu extract; winget perlu UAC).
- Python 3.10+ dengan `numpy` (`pip install -r requirements.txt`).
- FFmpeg + ffprobe di PATH (atau set `FFMPEG_BIN` / `FFPROBE_BIN`, atau `--ffmpeg`).

## Struktur

```
blender_house_pipeline/
├── run_pipeline.py              # orchestrator CLI
├── config.py                    # resolusi, FPS, gaya, durasi fase, loudness
├── blender_scripts/
│   ├── builder.py               # entry point blender --background --python
│   ├── materials.py             # shader prosedural kayu/beton/kaca/logam/daun/lampu
│   ├── floorplan.py             # denah parametrik: zoning, suite, bukaan (pure Python)
│   ├── concept_house.py         # model 3D rumah dari denah: struktur, fasad, interior
│   ├── concept_camera.py        # establishing + orbit + tur per ruangan (eye level)
│   ├── render_quality.py        # daylight portal di jendela + exposure + bloom
│   ├── house_generator.py       # generator rumah cutaway + timeline event
│   ├── camera_lighting.py       # kamera orbit 9:16 + siang/senja/malam (cutaway)
│   ├── architect_house.py       # rumah full 2 lantai, 7 ruang, atap gable (architect)
│   └── architect_camera.py      # orbit eksterior 360 + tur ruangan (architect)
├── audio/build_sfx_mixer.py     # SFX numpy (thud/click/chime/ambience)
├── exporter/plan_sheet.py       # lembar presentasi SVG: denah + jadwal ruang
├── exporter/finalize_video.py   # ffmpeg H.264 yuv420p + loudnorm + metadata
├── specs/                       # brief profesional: modern, tropical, scandi, classic...
└── output/                      # hasil render per proyek
```

## Perintah uji coba (PowerShell)

```powershell
cd D:\Project\blender_house_pipeline
pip install -r requirements.txt

# Cek perintah tanpa menjalankan Blender/ffmpeg (aman, cepat)
python run_pipeline.py --dry-run --quick --seed 42

# Uji coba cepat: 16 samples, render 0.5x lalu di-upscale ke 1080x1920, <=10 detik
python run_pipeline.py --quick --seed 42 --style modern

# Render satu variasi kualitas penuh
python run_pipeline.py --seed 7 --style tropical --seconds 18 --samples 64 --keep-frames

# Batch 5 variasi, tiap seed berurutan, durasi dibatasi 20 detik
python run_pipeline.py --batch 5 --seed 100 --style scandi --max-seconds 20

# MODE BARU: rumah full 2 lantai Skandinavia, eksterior 360 derajat lalu tur 7 ruangan
python run_pipeline.py --mode architect --seed 2026 --cinematic
python run_pipeline.py --mode architect --seed 7 --seconds 12 --samples 16 --scale 0.5 --cinematic

# Landscape 1920x1080 tanpa musik
python run_pipeline.py --mode architect --landscape --seed 2026 --cinematic

# VIDEO PANJANG ±65 DETIK: kecepatan konstruksi = Reels, lalu exterior siang/sore/malam + room tour
python run_pipeline.py --mode fullhouse --fast --landscape --seed 42 --seconds 65 --fps 60 --render-fps 30 --cinematic

# Versi panjang lambat 2:58 (konstruksi lebih santai)
python run_pipeline.py --mode fullhouse --landscape --seed 42 --seconds 178 --fps 60 --render-fps 30 --cinematic

# REELS 20 detik: konstruksi fullhouse bergaya cutaway, 9:16
python run_pipeline.py --reels --seed 42 --cinematic

# Timelapse konstruksi 6x lebih cepat (18 detik sumber -> 3 detik final), landscape + musik
python run_pipeline.py --mode cutaway --landscape --timelapse 6 --seconds 18 --cinematic

# MODE CONCEPT (jalur arsitek): denah parametrik + eksterior 360 + tur ruangan, 16:9, 90 detik
python run_pipeline.py --mode concept --landscape --spec specs/minimalis_modern_300.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/tropical_160.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/scandi_180.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/classic_260.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/futuristik_150.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/industrial_2_lantai.json --seconds 90 --fps 60 --render-fps 30 --samples 16 --cinematic
python run_pipeline.py --mode concept --landscape --spec specs/minimal_100.json --seconds 60 --fps 60 --render-fps 30 --samples 16 --cinematic

# Simpan scene.blend agar bisa dibuka di Blender / render still manual
python run_pipeline.py --mode concept --landscape --spec specs/minimalis_modern_300.json --seconds 30 --samples 8 --scale 0.25 --save-blend

# Jika Blender tidak ada di PATH (auto-detect juga mencari instalan portable di LOCALAPPDATA)
$env:BLENDER_BIN = "C:\Program Files\Blender Foundation\Blender 4.3\blender.exe"
python run_pipeline.py --seed 1 --style classic --quick
```

## Opsi penting

| Opsi | Fungsi |
|---|---|
| `--mode` | `cutaway` (konstruksi bertahap), `architect` (rumah full + tur), `fullhouse` (konstruksi full + tur panjang), `concept` (rumah parametrik sesuai `--spec`) |
| `--spec` | path/inline JSON berisi `style`, `area_m2`, `floors`, `bedrooms`, `bathrooms`, `title`, `description`, `tags`, opsional `features`/`orientation`/`pool` |
| `--label` | label nama folder output (mis. `minimalis_modern_300`) |
| `--reels` | Preset `fullhouse` 20 detik, 9:16 (maksimal Reels) |
| `--render-fps` | FPS render sumber; output tetap `--fps` (misal render 30 → output 60) |
| `--landscape` | Output 1920x1080 (16:9) alih-alih 1080x1920 (9:16) |
| `--timelapse N` | Percepat konstruksi N kali; render N fps lebih sedikit lalu dipercepat ffmpeg |
| `--music` | Musik latar opsional; **default tidak ada musik** (hanya SFX prosedural) |
| `--seed N` | Seed deterministik untuk geometri, furnitur, dan audio |
| `--style` | `modern`, `scandi`, `tropical`, `minimal`, `classic`, `futuristic`, `industrial` |
| `--batch N` | Jumlah variasi (seed = seed + index) |
| `--samples N` | Sample EEVEE/Cycles; pakai 16 untuk uji cepat |
| `--fps N` | Frame rate (default 60) |
| `--seconds N` | Durasi video |
| `--max-seconds N` | Memotong durasi ke batas tertentu |
| `--keep-frames` | Simpan frame PNG render (default: dihapus setelah finalisasi) |
| `--cinematic` | Grading kontras/saturasi + vignette halus + sedikit unsharp |
| `--quick` | samples 16, scale 0.5, durasi maks 10 detik |
| `--save-blend` | Simpan `scene.blend` di folder output untuk render ulang/still |
| `--engine cycles` | Ganti EEVEE ke Cycles |
| `--dry-run` | Cetak semua perintah tanpa eksekusi |

## Output

Setiap variasi menghasilkan folder `output/house_<style>_s<seed>_<waktu>_<index>/`:

```
timeline.json     # fase, event kemunculan objek, kamera, desain
design.json       # ringkasan desain rumah
audio.wav         # SFX prosedural
video.mp4         # MP4 final H.264 yuv420p 1080x1920 60fps
metadata.json     # ringkasan desain + draf judul/deskripsi Shorts/Reels
frames/           # hanya jika --keep-frames
```

## Catatan desain

- Mode `architect`: rumah tertutup lengkap (4 dinding, jendela besar, atap gable, balkon,
  terasa, taman), kamera orbit 360° dari semua sisi lalu masuk satu per satu ke
  foyer, ruang keluarga, dapur, ruang makan, tangga, kamar utama, kamar mandi, dan
  ruang kerja; ditutup dengan tampilan malam dari luar. Default 26 detik, lensa 18mm.
- Mode `concept` (jalur arsitek): `floorplan.py` menghasilkan denah nyata dari
  `area_m2`, `floors`, `bedrooms`, `bathrooms`, dan gaya. Zoning publik/privat/servis,
  koridor + inti tangga sejajar antar-lantai, master suite (kamar utama + walk-in +
  kamar mandi dalam), serta bukaan open-plan (foyer-living, dapur-makan). Setiap
  ruang layak huni mendapat jendela (daylight ratio 100%). `concept_house.py`
  membangun struktur kolom/balok, fasad berlapis, kanopi, balkon, carport + gerbang,
  kolam, lanskap, dan perabot + tirai + pencahayaan per ruang. Kamera interior
  memakai eye-level, fokus ke perabot utama, dan cut antar-ruangan agar tidak
  menembus dinding. `plan_sheet.py` menghasilkan lembar denah A3 dengan simbol
  pintu/jendela/bukaan dan jadwal ruang.
- Mode `fullhouse`: rumah lengkap dibangun bertahap (dinding depan sengaja ditunda
  sampai fase reveal agar interior terlihat seperti cutaway), lalu rumah jadi,
  eksterior 360°, tur 7 ruangan, dan penutup malam. Durasi default 178 detik.
- `render_quality.py` menambahkan area light lembut di dalam setiap jendela (siang
  alami), mematikan/shadow fill lampu ruangan secukupnya, memperbesar shadow pool,
  serta glare compositor halus agar lampu dan kaca bloom seperti kamera nyata.
- Material prosedural diperhalus: kayu ber-grain vertikal, lantai papan lurus,
  kaca transparan (bukan panel pekat), dan kain netral agar interior tidak norak.
- Semua model, material, dan audio dibuat prosedural; tidak ada path aset eksternal.
- Dinding depan sengaja dibuka dan orbit kamera dibatasi sekitar ±52° agar interior
  tidak tertutup saat kamera bergerak.
- Urutan fase: pondasi/pulau -> lantai & dinding cutaway -> pintu/jendela/tangga ->
  furnitur & lampu -> transisi siang ke senja/malam.
- Audio dinormalisasi ke -16 LUFS via `loudnorm`, video di-finalisasi tanpa watermark.
- Jika `--music <file>` diberikan, musik didekode ffmpeg ke PCM, di-loop/dipotong,
  dan di-duck otomatis saat SFX keras. Secara default tidak ada musik.
