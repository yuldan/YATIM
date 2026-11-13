#!/usr/bin/env bash
# Safe Windows C: cleanup for Hermes git-bash sessions.
# Cache/temp only — does NOT touch browser login/cookies or app account data.
# Usage: bash scripts/fast_clean_safe.sh
# Optional: USER_HOME=/c/Users/OtherUser bash scripts/fast_clean_safe.sh

set -u
U="${USER_HOME:-/c/Users/<USER>}"
L="$U/AppData/Local"
R="$U/AppData/Roaming"

echo "=== BEFORE ==="
df -h /c | tail -1

rm_glob() {
  local p
  for p in "$@"; do
    # shellcheck disable=SC2086
    rm -rf $p 2>/dev/null || true
  done
}

echo "=== Batch A: temp / system junk ==="
rm_glob \
  "$L/Temp/"* \
  "/c/Windows/Temp/"* \
  "$L/CrashDumps/"* \
  "$L/D3DSCache/"* \
  "$L/Microsoft/Windows/INetCache/"* \
  "$L/Microsoft/Windows/WER/"* \
  "/c/ProgramData/Microsoft/Windows/WER/"* \
  "/c/Windows/SoftwareDistribution/Download/"* \
  "/c/Windows/Logs/CBS/"* \
  "/c/Windows/Logs/DISM/"* \
  "/c/Windows/Logs/WindowsUpdate/"* \
  "$L/Microsoft/Windows/Explorer/thumbcache_"*.db \
  "$L/IconCache.db"

echo "=== Batch B: browser + electron caches only ==="
# Chrome / Edge — Cache folders only (NOT Cookies / Login Data / Local Storage)
for BR in \
  "$L/Google/Chrome/User Data/Default" \
  "$L/Microsoft/Edge/User Data/Default" \
  "$L/BraveSoftware/Brave-Browser/User Data/Default"
do
  rm_glob \
    "$BR/Cache/"* \
    "$BR/Code Cache/"* \
    "$BR/GPUCache/"* \
    "$BR/Service Worker/CacheStorage/"*
done
rm_glob \
  "$L/Google/Chrome/User Data/ShaderCache/"* \
  "$L/Google/Chrome/User Data/GrShaderCache/"* \
  "$R/discord/Cache/"* \
  "$R/discord/Code Cache/"* \
  "$R/discord/GPUCache/"* \
  "$R/Code/Cache/"* \
  "$R/Code/CachedData/"* \
  "$R/Code/CachedExtensionVSIXs/"* \
  "$R/Code/logs/"* \
  "$R/Cursor/Cache/"* \
  "$R/Cursor/CachedData/"* \
  "$R/Cursor/logs/"*

echo "=== Batch C: dev package caches ==="
rm_glob \
  "$L/npm-cache/"* \
  "$L/pip/Cache/"* \
  "$L/NuGet/"* \
  "$U/.nuget/packages/"* \
  "$L/pnpm/"* \
  "$L/pnpm-cache/"* \
  "$L/pnpm-store/"* \
  "$L/uv/"* \
  "$U/.cache/"* \
  "$L/ms-playwright/"* \
  "$L/ms-playwright-go/"* \
  "$L/Package Cache/"* \
  "$L/SquirrelTemp/"* \
  "$L/vcpkg/"* \
  "$L/cloud-code/"* \
  "$L/CEF/"* \
  "$L/cache/"*

echo "=== Batch D: game / GPU caches ==="
rm_glob \
  "$L/Roblox/logs/"* \
  "$L/Roblox/Downloads/"* \
  "$L/NVIDIA/GLCache/"* \
  "$L/NVIDIA/DXCache/"* \
  "$L/NVIDIA Corporation/NV_Cache/"* \
  "$L/AMD/DxCache/"* \
  "$L/Intel/ShaderCache/"* \
  "$L/Steam/htmlcache/"*

echo "=== Batch E: hibernate off + recycle ==="
powercfg.exe /hibernate off 2>/dev/null || true
powershell.exe -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue" 2>/dev/null || true

echo "=== AFTER ==="
df -h /c | tail -1
echo "Done. Browser logins and app account data were NOT touched."
