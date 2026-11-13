---
name: media-edit
description: Image/video/audio editing methodology — PIL transforms (resize/convert/crop/17 filters/enhance/text/watermark/collage/upscale/EXIF), ffmpeg video/audio (convert/trim/thumbnail/extract), batch recipes, quality rules. Use when operator asks to edit photos/images, make memes/watermarks/collages, convert media, strip EXIF, or process video/audio.
sources: pillow_docs, ffmpeg_docs, bounty_media_writeups
report_count: 8
---

## Tool (tool-first, RUN it)

`python yatim-media.py <cmd> --help` — 15 commands, all local, deterministic.
Via dispatcher: `python yatim.py media <cmd> -- --args`.

## Recipes

| Mau | Command |
|---|---|
| Info + EXIF intip | `info --in F` / `exif --in F` |
| Kecilkan/convert | `resize --in F --out O --w 800` / `convert --in F.png --out F.jpg` |
| Potong | `crop --in F --out O --box x0,y0,x1,y1` |
| Filter (17) | `filter --in F --out O --name vintage|bw|sepia|cold|warm|blur|sharp|edge|emboss|...` |
| Tajamkan/warna | `enhance --in F --out O --sharp 2.0 --color 1.3` |
| Teks meme | `text --in F --out O --text "TEKS" --pos bottom|top|center` |
| Watermark | `watermark --in F --out O --mark "NAMA" --opacity 128` |
| Kolase | `collage --ins a.jpg,b.jpg --out kol.jpg --cols 2` |
| Perbesar 2x | `upscale --in F --out O` |
| Bersih EXIF | `exif --in F --strip --out bersih.jpg` |
| Video convert/potong/thumb | `vconvert` / `trim --ss 5 --to 15` / `thumb --at 3` |
| Audio convert | `aconvert --in a.m4a --out a.mp3` |

## Rules

- Kerja pada COPY, jangan overwrite asli (selalu `--out` baru).
- EXIF strip sebelum share file sensitif (GPS leak = PII).
- Teks/watermark: kontras (kotak hitam + putih) agar kebaca di semua background.
- Batch: loop shell atas banyak file, 1 command per file, log output.
- Batas jujur: upscale 2x Lanczos (bukan "AI enhance"); filter deterministik (bukan generate). Kalau operator minta generate/faceswap/deepfake → katakan BISA-nya transform di atas, tawarkan yang terdekat (collage + text + filter).
