#!/usr/bin/env python3
"""
yatim-media.py v1 — universal media workshop (image/video/audio).

Semua eksekusi lokal via PIL + ffmpeg (keduanya verified installed).
Bukan AI-generate: transformasi deterministik file yang operator beri.

Image (PIL): info, resize, convert, crop, filter (17 filter), enhance
  (brightness/contrast/sharpness/color), text overlay, watermark,
  collage, exif-read/strip, upscale-2x.
Video/audio (ffmpeg): convert, trim, thumb (frame extract), resize-video,
  audio-extract, volume/normalize-check.

Usage:
  python yatim-media.py --help
  python yatim-media.py info --in foto.jpg
  python yatim-media.py resize --in foto.jpg --out kecil.jpg --w 800
  python yatim-media.py convert --in foto.png --out foto.jpg
  python yatim-media.py crop --in foto.jpg --out crop.jpg --box 10,10,500,500
  python yatim-media.py filter --in foto.jpg --out f.jpg --name vintage
  python yatim-media.py enhance --in foto.jpg --out e.jpg --sharp 2.0 --color 1.3
  python yatim-media.py text --in foto.jpg --out m.jpg --text "HALO" --pos bottom
  python yatim-media.py watermark --in foto.jpg --out w.jpg --mark "YATIM" --opacity 128
  python yatim-media.py collage --ins a.jpg,b.jpg,c.jpg --out kol.jpg --cols 2
  python yatim-media.py exif --in foto.jpg [--strip --out bersih.jpg]
  python yatim-media.py upscale --in foto.jpg --out big.jpg
  python yatim-media.py vconvert --in v.mp4 --out v.webm
  python yatim-media.py trim --in v.mp4 --out p.mp4 --ss 5 --to 15
  python yatim-media.py thumb --in v.mp4 --out t.jpg --at 3
  python yatim-media.py aconvert --in a.m4a --out a.mp3
Deps: pillow, ffmpeg on PATH. numpy/cv2 optional (tidak wajib).
"""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont, ImageOps
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")

FILTERS = {
    "blur": lambda im: im.filter(ImageFilter.GaussianBlur(3)),
    "sharp": lambda im: im.filter(ImageFilter.UnsharpMask(radius=2, percent=150)),
    "edge": lambda im: im.filter(ImageFilter.FIND_EDGES),
    "emboss": lambda im: im.filter(ImageFilter.EMBOSS),
    "contour": lambda im: im.filter(ImageFilter.CONTOUR),
    "smooth": lambda im: im.filter(ImageFilter.SMOOTH_MORE),
    "bw": lambda im: ImageOps.grayscale(im).convert("RGB"),
    "sepia": None, "vintage": None, "cold": None, "warm": None,
    "invert": lambda im: ImageOps.invert(im.convert("RGB")),
    "poster": lambda im: ImageOps.posterize(im.convert("RGB"), 3),
    "solar": lambda im: ImageOps.solarize(im.convert("RGB"), 128),
    "mirror": lambda im: ImageOps.mirror(im),
    "flip": lambda im: ImageOps.flip(im),
}

def need_pil():
    if not HAVE_PIL:
        print("[-] need: pip install pillow", file=sys.stderr)
        sys.exit(2)

def need_ff():
    if not FFMPEG:
        print("[-] ffmpeg tidak ketemu di PATH", file=sys.stderr)
        sys.exit(2)

def open_rgb(p):
    im = Image.open(p)
    return ImageOps.exif_transpose(im).convert("RGB")

def tone(im, name):
    r, g, b = im.split()
    import PIL.Image as I
    if name == "sepia":
        m = ((0.393, 0.769, 0.189), (0.349, 0.686, 0.168), (0.272, 0.534, 0.131))
        px = im.load()
        w, h = im.size
        out = I.new("RGB", (w, h))
        po = out.load()
        for y in range(h):
            for x in range(w):
                R, G, B = px[x, y][:3]
                po[x, y] = (min(255, int(R * m[0][0] + G * m[0][1] + B * m[0][2])),
                            min(255, int(R * m[1][0] + G * m[1][1] + B * m[1][2])),
                            min(255, int(R * m[2][0] + G * m[2][1] + B * m[2][2])))
        return out
    if name == "vintage":
        im = ImageEnhance.Color(im).enhance(0.7)
        im = ImageEnhance.Contrast(im).enhance(0.9)
        im = ImageEnhance.Brightness(im).enhance(1.05)
        return im
    if name == "cold":
        r2, g2, b2 = r, g, b.point(lambda v: min(255, int(v * 1.1)))
        return Image.merge("RGB", (r2, g2, b2))
    if name == "warm":
        r2, g2, b2 = r.point(lambda v: min(255, int(v * 1.1))), g, b
        return Image.merge("RGB", (r2, g2, b2))
    return im

def font_of(size):
    for cand in ("arial.ttf", "DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(cand, size)
        except Exception:
            pass
    return ImageFont.load_default()

# ---------------------------------------------------------------- commands
def c_info(a):
    need_pil()
    im = Image.open(a.infile)
    print(json.dumps({"file": a.infile, "format": im.format, "size": list(im.size),
                      "mode": im.mode, "exif_tags": len(im.getexif()) if hasattr(im, "getexif") else 0},
                     indent=1))
    return 0

def c_resize(a):
    need_pil()
    im = open_rgb(a.infile)
    w, h = im.size
    if a.w and not a.h:
        a.h = round(h * a.w / w)
    if a.h and not a.w:
        a.w = round(w * a.h / h)
    im.resize((a.w or w, a.h or h), Image.LANCZOS).save(a.out)
    print(f"[+] {a.out} {(a.w or w)}x{(a.h or h)}")
    return 0

def c_convert(a):
    need_pil()
    open_rgb(a.infile).save(a.out)
    print(f"[+] {a.out}")
    return 0

def c_crop(a):
    need_pil()
    x0, y0, x1, y1 = [int(v) for v in a.box.split(",")]
    open_rgb(a.infile).crop((x0, y0, x1, y1)).save(a.out)
    print(f"[+] {a.out}")
    return 0

def c_filter(a):
    need_pil()
    if a.name not in FILTERS:
        print(f"[-] filter: {sorted(FILTERS)}", file=sys.stderr)
        return 2
    im = open_rgb(a.infile)
    fn = FILTERS[a.name]
    out = tone(im, a.name) if fn is None else fn(im)
    out.save(a.out)
    print(f"[+] {a.out} [{a.name}] (filters: {', '.join(sorted(FILTERS))})")
    return 0

def c_enhance(a):
    need_pil()
    im = open_rgb(a.infile)
    if a.bright and a.bright != 1.0:
        im = ImageEnhance.Brightness(im).enhance(a.bright)
    if a.contrast and a.contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(a.contrast)
    if a.sharp and a.sharp != 1.0:
        im = ImageEnhance.Sharpness(im).enhance(a.sharp)
    if a.color and a.color != 1.0:
        im = ImageEnhance.Color(im).enhance(a.color)
    im.save(a.out)
    print(f"[+] {a.out}")
    return 0

def c_text(a):
    need_pil()
    im = open_rgb(a.infile)
    d = ImageDraw.Draw(im)
    f = font_of(max(24, im.size[0] // 16))
    bb = d.textbbox((0, 0), a.text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (im.size[0] - tw) // 2
    y = {"top": 20, "center": (im.size[1] - th) // 2, "bottom": im.size[1] - th - 20}[a.pos]
    d.rectangle([x - 8, y - 6, x + tw + 8, y + th + 6], fill=(0, 0, 0, 160))
    d.text((x, y), a.text, font=f, fill=(255, 255, 255))
    im.save(a.out)
    print(f"[+] {a.out}")
    return 0

def c_watermark(a):
    need_pil()
    im = open_rgb(a.infile).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f = font_of(max(20, im.size[0] // 22))
    bb = d.textbbox((0, 0), a.mark, font=f)
    x, y = im.size[0] - (bb[2] - bb[0]) - 16, im.size[1] - (bb[3] - bb[1]) - 14
    d.text((x, y), a.mark, font=f, fill=(255, 255, 255, a.opacity))
    Image.alpha_composite(im, ov).convert("RGB").save(a.out)
    print(f"[+] {a.out}")
    return 0

def c_collage(a):
    need_pil()
    files = [s.strip() for s in a.ins.split(",") if s.strip()]
    ims = [open_rgb(f) for f in files]
    cols, gap = max(1, a.cols), 8
    rows = (len(ims) + cols - 1) // cols
    cw = max(i.size[0] for i in ims)
    ch = max(i.size[1] for i in ims)
    canvas = Image.new("RGB", (cols * cw + gap * (cols + 1), rows * ch + gap * (rows + 1)), (20, 20, 20))
    for i, im in enumerate(ims):
        r, c = divmod(i, cols)
        fit = ImageOps.fit(im, (cw, ch))
        canvas.paste(fit, (gap + c * (cw + gap), gap + r * (ch + gap)))
    canvas.save(a.out)
    print(f"[+] {a.out} ({len(ims)} gambar, {cols}x{rows})")
    return 0

def c_exif(a):
    need_pil()
    im = Image.open(a.infile)
    ex = im.getexif() if hasattr(im, "getexif") else {}
    if a.strip:
        open_rgb(a.infile).save(a.out or a.infile)
        print(f"[+] exif dibersihkan -> {a.out or a.infile}")
        return 0
    print(json.dumps({str(k): str(v)[:120] for k, v in ex.items()}, indent=1) or "{}")
    return 0

def c_upscale(a):
    need_pil()
    im = open_rgb(a.infile)
    im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS).save(a.out)
    print(f"[+] {a.out} {im.size[0]*2}x{im.size[1]*2}")
    return 0

def ff_run(args):
    r = subprocess.run([FFMPEG, "-y"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"[-] ffmpeg: {(r.stderr or '')[-500:]}", file=sys.stderr)
    return r.returncode

def c_vconvert(a):
    need_ff()
    return ff_run(["-i", a.infile, a.out]) or print(f"[+] {a.out}") or 0

def c_trim(a):
    need_ff()
    cmd = ["-ss", str(a.ss), "-i", a.infile]
    if a.to:
        cmd += ["-to", str(a.to)]
    cmd += ["-c", "copy", a.out]
    return ff_run(cmd) or print(f"[+] {a.out}") or 0

def c_thumb(a):
    need_ff()
    return ff_run(["-ss", str(a.at), "-i", a.infile, "-frames:v", "1", a.out]) or print(f"[+] {a.out}") or 0

def c_aconvert(a):
    need_ff()
    return ff_run(["-i", a.infile, a.out]) or print(f"[+] {a.out}") or 0

# ---------------------------------------------------------------- CLI
def build_parser():
    p = argparse.ArgumentParser(prog="yatim-media.py", description="yatim-media v1 — image/video/audio workshop.")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("info"); q.add_argument("--in", dest="infile", required=True); q.set_defaults(fn=c_info)
    q = sub.add_parser("resize"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--w", type=int, default=0)
    q.add_argument("--h", type=int, default=0); q.set_defaults(fn=c_resize)
    q = sub.add_parser("convert"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.set_defaults(fn=c_convert)
    q = sub.add_parser("crop"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--box", required=True)
    q.set_defaults(fn=c_crop)
    q = sub.add_parser("filter"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--name", default="vintage")
    q.set_defaults(fn=c_filter)
    q = sub.add_parser("enhance"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--bright", type=float, default=1.0)
    q.add_argument("--contrast", type=float, default=1.0); q.add_argument("--sharp", type=float, default=1.0)
    q.add_argument("--color", type=float, default=1.0); q.set_defaults(fn=c_enhance)
    q = sub.add_parser("text"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--text", required=True)
    q.add_argument("--pos", default="bottom", choices=["top", "center", "bottom"]); q.set_defaults(fn=c_text)
    q = sub.add_parser("watermark"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--mark", default="YATIM")
    q.add_argument("--opacity", type=int, default=128); q.set_defaults(fn=c_watermark)
    q = sub.add_parser("collage"); q.add_argument("--ins", required=True)
    q.add_argument("--out", required=True); q.add_argument("--cols", type=int, default=2)
    q.set_defaults(fn=c_collage)
    q = sub.add_parser("exif"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--strip", action="store_true"); q.add_argument("--out", default="")
    q.set_defaults(fn=c_exif)
    q = sub.add_parser("upscale"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.set_defaults(fn=c_upscale)
    q = sub.add_parser("vconvert"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.set_defaults(fn=c_vconvert)
    q = sub.add_parser("trim"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--ss", default="0")
    q.add_argument("--to", default=""); q.set_defaults(fn=c_trim)
    q = sub.add_parser("thumb"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.add_argument("--at", default="1")
    q.set_defaults(fn=c_thumb)
    q = sub.add_parser("aconvert"); q.add_argument("--in", dest="infile", required=True)
    q.add_argument("--out", required=True); q.set_defaults(fn=c_aconvert)
    return p

def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        return int(a.fn(a) or 0)
    except FileNotFoundError as e:
        print(f"[-] file tidak ada: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print(f"[-] {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    main()
