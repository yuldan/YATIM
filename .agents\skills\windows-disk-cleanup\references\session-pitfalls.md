# Session pitfalls — Windows disk cleanup (Hermes/git-bash)

## Bash mangles PowerShell `$` variables

**Symptom:** `Missing ')' in method call`, `Unexpected token`, `=SilentlyContinue` alone, `$_` gone from scriptblocks.

**Cause:** Hermes terminal = git-bash. Unquoted `$ErrorActionPreference`, `$_`, `$sum`, `$_.Length`, `$env:TEMP` get expanded/stripped before PowerShell sees them.

**Fix:** Always write a `.ps1` file (prefer D:) and run:
```
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\path\script.ps1"
```
Never multi-line PowerShell one-liners with `$` via bash `-Command "..."`.

## Deep size scan hangs when C: is full

**Symptom:** `du -sh AppData/*`, recursive `Measure-Object`, or full Local scan timeout 120–600s.

**Fix:**
- Urgency (0 free / "cepetin"): skip scan, delete known paths, report `df -h`.
- Non-urgent: size only specific heavy candidates (Google, Roblox, Programs, Package Cache), not whole tree.
- `Local\Application Data` looking huge = junction/alias — ignore.

## Free space shrinks minutes after clean

**Not a bug.** Open Chrome/Steam/Discord/Roblox rebuild caches. Locked files left residual junk.

Explain in 1–2 lines. For max free: close apps → re-run cache batches.

## Playwright / bug-bounty video sessions refill C: to 0

**Symptom:** After `poc_idor_*.py` / Playwright 1080p recording, C: back to 100% full.

**Heavy paths:**
- `Local\ms-playwright` (browser + ffmpeg builds)
- `Local\Temp` (Chrome profiles, webm intermediates)
- Multi-profile Chrome Cache rebuild
- Evidence webm/mp4 if accidentally written under C: (always write under D: project)

**Fix order:** PS1 on D: → clear Temp + ms-playwright + Chrome caches (all profiles) + hibernate off.  
Do **not** `rm -rf /c/Users/.../Temp/*` via bash when C: is 0 free — often times out 120s+; use PowerShell `.ps1` on D: instead.

## Baseline free may jump mid-clean

`df` can show 0 free, then PS1 reports BEFORE free ~8GB (other process freed / delayed). Always report AFTER free from same tool.

## Access denied / file in use

Skip locked paths, continue. Common locks:
- Chrome: Cache journal, Safe Browsing stores, optimization_guide models, GPUPersistentCache
- Steam htmlcache
- Temp\DrissionPage automation profiles
- pagefile/hiberfil (system)

Don't kill user apps unless they ask.

## Writing work files to C: when full

Creating scripts under `C:\Users\...` can fail or worsen 0-byte free. Put `.ps1` / logs / temp under D: project path.

## Multi-profile Chrome under-cleaned

Cleaning only `Default\` leaves Profile 1/2/4/5/6/11 caches. Loop all profile dirs + global Shader/Graphite/component caches.

## Roblox Versions bloat

Multiple folders under `Local\Roblox\Versions\`. Keep newest by LastWriteTime; delete older. Also clear logs/Downloads/rbx-storage — not the whole Roblox tree.
