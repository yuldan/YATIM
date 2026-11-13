---
name: windows-disk-cleanup
description: >-
  Bersihkan disk Windows (terutama C: full) dengan cepat: hapus temp/cache
  yang aman, jaga data akun browser dan app penting. Untuk urgensi 100% full
  skip scan dulu, delete known paths langsung.
triggers:
  - C: full / disk penuh / storage full / low disk space
  - hapus cache / bersihin temp / clean disk Windows
  - user bilang cepetin saat disk full
  - free space 0 / cannot write / no space left
context:
  - User prefers Indonesian, short action-first replies.
  - "User machine: C: ~117GB small system drive; D: has more free space — write scripts/temp work to D: when C: is full."
  - NEVER delete Chrome/Edge account data (Cookies, Login Data, Local Storage, Preferences, Extensions).
---

# windows-disk-cleanup

Bersihin C: (atau drive lain) saat full — cepat, aman, tanpa bikin user logout dari Chrome/app.

## 0. Urgency mode (C: = 0 free / user bilang "cepetin" / "kenapa C full lagi")

JANGAN:
- Deep `du` / recursive size scan dulu (hang/timeout di AppData)
- Write script ke C: (gagal / nambah penuh)
- PowerShell one-liner panjang lewat bash (variabel `$...` sering ke-strip/mangle)
- `rm -rf /c/Users/.../Temp/*` via bash saat 0 free — sering **timeout 120s+**; pakai PS1 di D:

LANGSUNG:
1. `df -h /c` sekali untuk baseline
2. Tulis/run `.ps1` di **D:** (multi-profile Chrome cache + Temp + ms-playwright + Package Cache + hibernate off) — pattern `hermes/fast_clean_c.ps1`
3. `powercfg /hibernate off` + `Clear-RecycleBin`
4. `df -h /c` lagi + notif success
5. Baru optional: size check folder sisa

**Trigger umum C: 0 lagi:** Playwright 1080p IDOR video sessions (`Local\ms-playwright`, Temp profiles, Chrome multi-profile rebuild). Setelah sesi video → clean Batch A+B+C dulu sebelum hunt lanjut.

Script/PS1 tulis ke D: (atau project dir di D:), bukan C:\Users\...

## 1. Default protect list (JANGAN HAPUS)

User eksplisit: data akun Chrome + data app penting aman.

Browser (Chrome / Edge / Brave) — HAPUS HANYA cache folders:
- `...\User Data\Default\Cache`
- `...\User Data\Default\Code Cache`
- `...\User Data\Default\GPUCache`
- `...\User Data\Default\Service Worker\CacheStorage`
- `...\User Data\ShaderCache` / `GrShaderCache`

JANGAN sentuh:
- `Cookies`, `Login Data`, `Web Data`, `Preferences`, `Local Storage`, `Session Storage`, `Extensions`, `Bookmarks`, `History`, profile root files

App data penting (settings/akun) — jangan wipe folder root:
- Discord: hapus `Cache`, `Code Cache`, `GPUCache`, `blob_storage` saja — biarkan `Local Storage` / leveldb login
- VS Code / Cursor: hapus `Cache`, `CachedData`, `CachedExtensionVSIXs`, `logs` — biarkan `User/`, settings, extensions
- Roblox: hapus `logs`, `Downloads` saja — jangan wipe seluruh Local\Roblox
- WhatsApp / Telegram / Proton / Steam games: cache/htmlcache saja, bukan tdata/user data penuh

Jangan hapus tanpa minta dulu:
- `pagefile.sys` (butuh system setting)
- `Docker` / `wsl` VHDX
- `Windows\Installer`, `WinSxS` (pakai DISM, bukan rd)
- Project folders, Documents, Downloads (kecuali `*.tmp` / `*.log` / `*.dmp`)

## 2. Safe delete batches (urutan cepat)

Path di bawah relatif ke `/c` (git-bash) atau `C:\` (PowerShell).

### Batch A — temp dan system junk (paling aman, paling sering free space)
```
/c/Users/<USER>/AppData/Local/Temp/*
/c/Windows/Temp/*
/c/Users/<USER>/AppData/Local/CrashDumps/*
/c/Users/<USER>/AppData/Local/D3DSCache/*
/c/Users/<USER>/AppData/Local/Microsoft/Windows/INetCache/*
/c/Users/<USER>/AppData/Local/Microsoft/Windows/WER/*
/c/ProgramData/Microsoft/Windows/WER/*
/c/Windows/SoftwareDistribution/Download/*
/c/Windows/Logs/CBS/*  /c/Windows/Logs/DISM/*  /c/Windows/Logs/WindowsUpdate/*
thumbcache_*.db di Local\Microsoft\Windows\Explorer\
```

### Batch B — browser + electron caches only
Chrome/Edge Default Cache + Code Cache + GPUCache + SW CacheStorage + ShaderCache  
Discord Cache/Code Cache/GPUCache  
Code/Cursor Cache + CachedData + logs

### Batch C — dev package caches (rebuild on demand)
```
Local\npm-cache, Local\pip\Cache, Local\NuGet, ~\.nuget\packages
Local\pnpm / pnpm-cache / pnpm-store, Local\uv, ~\.cache
Local\ms-playwright, Local\Package Cache, Local\SquirrelTemp
Local\vcpkg (cache only if present)
```

### Batch D — game/GPU caches
```
Local\Roblox\logs, Local\Roblox\Downloads
Local\NVIDIA\GLCache, DXCache, NVIDIA Corporation\NV_Cache
Local\AMD\DxCache, Local\Intel\ShaderCache
Local\Steam\htmlcache
```

### Batch E — free big system file
```
powercfg /hibernate off   # removes C:\hiberfil.sys if present
Clear-RecycleBin -Force
```

Optional (butuh admin, lebih lambat):  
`dism /Online /Cleanup-Image /StartComponentCleanup` — jangan default di urgency mode.

## 3. Execution notes (Hermes on Windows / git-bash)

1. Prefer bash `rm -rf` untuk bulk delete di session Hermes (shell = git-bash). Lebih andal daripada PowerShell string lewat quoting berlapis.
2. Kalau butuh PowerShell: tulis `.ps1` ke path di D: lalu  
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\...\clean.ps1"`  
   JANGAN PowerShell one-liner inline lewat bash. Bash expand `$var` / `$_` / `$sum` / `$_.Length` → syntax PS hancur (Missing ')', Unexpected token). Bahkan `$_` di scriptblock `ForEach-Object` ikut ke-strip. Selalu file `.ps1`.
3. JANGAN andalkan `du -sh` / deep recursive Measure-Object di seluruh AppData saat C: full — timeout 2–10 menit, user frustasi. Urgency: skip scan. Non-urgent: scan folder target spesifik saja, atau robocopy /L per path.
4. File locked ("Access is denied" / "used by another process"): skip, lanjut path lain. Jangan hang retry. Report: "sebagian terkunci karena Chrome/Steam masih jalan — tutup dulu untuk free maksimal".
5. Baseline dan report: selalu `df -h /c` before/after. Report free GB + apa yang dihapus + apa yang dilindungi.
6. Notif saat selesai (user preference):  
   `bash "D:/[REDACTED]/reverse engenering/hermes/notif_system/notify.sh" --success "Disk C dibersihin" "Free: X GB"`
7. Username path: `${USERPROFILE}` (bukan hostname). Script/temp work tulis ke D: saat C: ketat.
## 4. Response style untuk user ini

- Bahasa Indonesia, pendek, action dulu.
- Kalau full + urgent: 1 baris status lalu langsung delete, bukan tanya permission per folder (kecuali protect list section 1).
- Jangan jelaskan teori disk management.
- Akhiri dengan: before/after free, list ringkas yang dihapus, konfirmasi akun Chrome aman.

## 5. Free space "berkurang sendiri" / C: full lagi — NORMAL

User sering kaget free 14 GB jadi 13.x GB, atau C: tiba-tiba 0 lagi. Jelaskan singkat, jangan panik re-scan:

- Chrome/Edge/Steam/Discord yang masih NYALA langsung rebuild Cache + ShaderCache
- **Bug-bounty Playwright video PoC** sangat agresif: `Local\ms-playwright`, `Local\Temp`, webm intermediates, multi Chrome profile automation — sesi rekaman IDOR 1080p sering bikin C: 0 free lagi
- Temp automation (DrissionPage, playwright) nulis lagi ke Local\Temp
- Windows Update / Delivery Optimization / thumbnail rebuild
- File terkunci (Access denied) saat clean → free kurang maksimal sampai app ditutup

Untuk free lebih besar: minta user tutup Chrome/Steam dulu, lalu ulang Batch B. Jangan bilang "clean gagal".
Setelah sesi video/Playwright panjang: prioritas clean `ms-playwright` + Temp + Chrome multi-profile Cache — skip deep scan.

## 6. Multi-profile Chrome (wajib)

Jangan cuma `Default\`. Di mesin user ada banyak profile:
`Default`, `Profile 1`, `Profile 2`, `Profile 4`, `Profile 5`, `Profile 6`, `Profile 11`, `System Profile`.

Loop semua subdir di `...\Chrome\User Data\` yang punya folder `Cache` / `Code Cache`, clear cache-only di tiap profile. Global juga:
`ShaderCache`, `GrShaderCache`, `GraphiteDawnCache`, `GPUPersistentCache`, `component_crx_cache`, `extensions_crx_cache`, `BrowserMetrics`, `optimization_guide_model_store`, `old_ShaderCache_*`.

Login/Cookies/Local Storage/Preferences/Extensions TETAP jangan disentuh di SEMUA profile.

## 7. Roblox: keep newest Versions only

`Local\Roblox\Versions\` sering 2+ client version. Safe:
- hapus `logs`, `Downloads`, `OTAPatchBackups`, `tmp-capture-storage`, `rbx-storage*`
- sort Versions by LastWriteTime desc, KEEP [0], `rd /s /q` sisanya

Jangan wipe root Roblox (settings/login lokal).

## 8. Heavy folders tipikal di mesin user (C: ~117GB)

Setelah clean cache, yang masih besar biasanya:
- `Local\Google` (~5 GB) — multi-profile + model cache; butuh Chrome closed
- `Local\Roblox` (~3 GB) — Versions + storage
- `Local\Programs\Python` (~3 GB) — install, bukan cache (tanya sebelum hapus)
- `Local\Programs\Antigravity IDE` (~1 GB)
- `ProgramData\Package Cache` (~1 GB) — installer leftovers, safe clear
- `pagefile.sys` (8–16 GB) — system; pindah ke D: butuh admin + restart, minta dulu

`Local\Application Data` muncul besar di scan = junction/alias, BUKAN folder real terpisah. Abaikan.

## 9. Kalau masih kurang free

Tawarkan (minta konfirmasi) opsi lebih agresif:
1. Tutup Chrome/Steam → ulang cache clean
2. Old Roblox Versions (section 7)
3. Windows.old
4. DISM StartComponentCleanup (boleh /ResetBase kalau desperate)
5. Pindah pagefile ke D: / kurangi pagefile
6. Docker/WSL VHD compact
7. Uninstall app besar di C:\Program Files atau Local\Programs (Python/IDE lama)
8. Pindah dev caches ke D: (npm/pip config)

Jangan otomatis jalankan opsi di atas tanpa bilang dulu.

## Support files

- `scripts/fast_clean_safe.sh` — batch A–E cache-only (git-bash), jaga data akun
- `scripts/disk_clean_big.ps1` — multi-profile Chrome + Roblox Versions keep-newest + DISM (tulis/run dari D:)
- `references/safe-vs-unsafe-paths.md` — checklist protect vs wipe
- `references/session-pitfalls.md` — bash/PS mangling, locked files, free-space shrink
