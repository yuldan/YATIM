# install-pack.ps1 — installer paket yatim-full (Windows PowerShell 5.1+).
# Idempotent, aman di-run ulang. Jalankan dari root paket hasil unzip.
# Usage: powershell -ExecutionPolicy Bypass -File install-pack.ps1
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

Write-Host "[0] yatim-full pack installer (windows)"
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Write-Host "install Python 3.10+: winget install Python.Python.3.11"; exit 1 }
python --version

Write-Host "[1] deps (requests urllib3)..."
$oldEAP = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
python -m pip install requests urllib3 2>&1 | Out-Null
$ErrorActionPreference = $oldEAP

Write-Host "[2] ffmpeg (opsional, untuk yatim-media video/audio)..."
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
  Write-Host "  ffmpeg tidak ada — bila butuh video/audio: winget install Gyan.FFmpeg"
}

Write-Host "[3] compile semua tool..."
$tools = @("yatim.py","yatim-core.py","yatim-black.py","yatim-exploit.py","yatim-unknown.py",
  "yatim-force.py","yatim-ad.py","yatim-nday.py","paytools.py","yatim-zero.py",
  "yatim-idcheck.py","yatim-sync-identity.py","yatim-evasion.py","yatim-apex.py",
  "yatim-criminal.py","yatim-media.py","dbdumpx.py","wafbypassx.py","recon.py",
  "coldlock_check.py","sync-pack.py")
python -m py_compile $tools
Write-Host "  compile OK"

Write-Host "[4] verifikasi..."
python yatim.py selfcheck
python recon.py --list-stages | Select-Object -First 3
python coldlock_check.py selftest 2>&1 | Select-Object -Last 1
python depcheck.py

Write-Host ""
Write-Host "OK. Taruh folder ini sebagai project root, buka di opencode,"
Write-Host "restart opencode 1x, lalu /coldlock  (harus PASS v1.2+)."
Write-Host "Mulai: python yatim.py list"
