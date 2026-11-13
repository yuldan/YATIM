# Safe vs unsafe paths (Windows C: cleanup)

User rule (session 2026-07-21): hapus cache/data ga penting saja; **penting jangan data akun Chrome** dan data app penting.

## Safe to wipe (cache / temp / rebuildable)

| Path pattern | Notes |
|---|---|
| `%TEMP%`, `%LOCALAPPDATA%\Temp`, `C:\Windows\Temp` | Always OK |
| `%LOCALAPPDATA%\CrashDumps` | OK |
| `%LOCALAPPDATA%\D3DSCache` | DirectX shader cache |
| `...\Chrome\User Data\Default\Cache` (+ Code Cache, GPUCache, SW CacheStorage) | Cache only |
| Same for Edge / Brave | Cache only |
| `...\Chrome\User Data\ShaderCache`, `GrShaderCache` | OK |
| `%APPDATA%\discord\Cache` (+ Code Cache, GPUCache) | Keep Local Storage |
| `%APPDATA%\Code\Cache`, `CachedData`, `logs` | Keep User/ + extensions |
| Same Cursor paths | Keep User/ |
| npm / pip / NuGet / pnpm / uv / `.cache` | Rebuild on next install |
| `%LOCALAPPDATA%\Roblox\logs`, `Downloads` | Not whole Roblox folder |
| NVIDIA/AMD/Intel GPU shader caches | OK |
| `SoftwareDistribution\Download` | Windows Update payload cache |
| WER, CBS/DISM/WU logs | OK |
| `thumbcache_*.db`, `IconCache.db` | Rebuilds |
| Recycle Bin | OK |
| `hiberfil.sys` via `powercfg /hibernate off` | OK if user OK no hibernate |

## Protected (do not delete without explicit ask)

| Path / file | Why |
|---|---|
| Chrome/Edge `Cookies`, `Login Data`, `Web Data` | Accounts |
| `Local Storage`, `Session Storage`, `IndexedDB` | App/session state |
| `Preferences`, `Secure Preferences`, `Bookmarks`, `History` | Profile |
| `Extensions\` | Installed extensions |
| Discord `Local Storage`, leveldb under app data | Login |
| VS Code / Cursor `User\` | settings.json, keybindings |
| Full `%LOCALAPPDATA%\Roblox` wipe | May drop installs/config |
| Telegram `tdata` (except obvious temp) | Accounts |
| WhatsApp / Proton full Local folders | Accounts |
| `pagefile.sys` | System paging — change via sys settings |
| Docker / WSL `ext4.vhdx` | Entire distro disks |
| `C:\Windows\Installer`, `WinSxS` | Use DISM, not rd |
| User Documents / project trees / Downloads (except tmp/log/dmp) | User files |

## Urgency pitfalls learned this session

1. **Deep size scan first = hang** when C: is 0 free. Delete known paths first; scan later only if still tight.
2. **Write cleanup scripts to D:** not C: when C: is full.
3. **PowerShell `$vars` via bash one-liner mangle** — use `.ps1` file on D: or pure bash `rm -rf`.
4. **Observed win on this machine:** 0 free → ~14 GB free after batches A–E + hibernate off (hiberfil was ~3 GB; pagefile ~15 GB left alone).
