#!/usr/bin/env bash
# install-pack.sh — installer paket yatim-full (Linux / macOS / WSL).
# Idempotent, aman di-run ulang. Jalankan dari root paket hasil unzip.
# Usage: bash install-pack.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "[0] yatim-full pack installer (linux/mac)"
command -v python3 >/dev/null || { echo "install python3 dulu: sudo apt install python3 python3-pip  |  brew install python3"; exit 1; }
python3 --version

echo "[1] deps (requests urllib3)..."
python3 -m pip install requests urllib3 >/dev/null 2>&1 || \
python3 -m pip install --break-system-packages requests urllib3

echo "[2] ffmpeg (opsional, untuk yatim-media video/audio)..."
if ! command -v ffmpeg >/dev/null; then
  echo "  ffmpeg tidak ada — install bila butuh video/audio:"
  echo "  ubuntu: sudo apt install ffmpeg | mac: brew install ffmpeg | arch: sudo pacman -S ffmpeg"
else
  ffmpeg -version 2>/dev/null | head -1
fi

echo "[3] compile semua tool..."
python3 -m py_compile yatim.py yatim-core.py yatim-black.py yatim-exploit.py \
  yatim-unknown.py yatim-force.py yatim-ad.py yatim-nday.py paytools.py \
  yatim-zero.py yatim-idcheck.py yatim-sync-identity.py yatim-evasion.py \
  yatim-apex.py yatim-criminal.py yatim-media.py dbdumpx.py wafbypassx.py \
  recon.py coldlock_check.py sync-pack.py
echo "  compile OK"

echo "[4] verifikasi..."
python3 yatim.py selfcheck
python3 recon.py --list-stages | head -3
python3 coldlock_check.py selftest 2>&1 | tail -1
python3 depcheck.py || true

echo ""
echo "OK. Taruh folder ini sebagai project root, buka di opencode,"
echo "restart opencode 1x, lalu /coldlock  (harus PASS v1.2+)."
echo "Mulai: python3 yatim.py list"
