# Cache-only aggressive clean for C:. Run from D: when C: is tight.
# Protects: Chrome/Edge Login Data, Cookies, Local Storage, Preferences, Extensions.
# Usage:
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\...\disk_clean_big.ps1"

$ErrorActionPreference = 'SilentlyContinue'

function Show-Free([string]$label) {
  $d = Get-PSDrive C
  Write-Host ("[{0}] Free: {1:N2} GB | Used: {2:N2} GB" -f $label, ($d.Free/1GB), ($d.Used/1GB))
}
function Clear-Dir([string]$path) {
  if (-not (Test-Path -LiteralPath $path)) { return }
  Write-Host ("CLR {0}" -f $path)
  Get-ChildItem -LiteralPath $path -Force -ErrorAction SilentlyContinue | ForEach-Object {
    try {
      if ($_.PSIsContainer) { cmd /c ("rd /s /q `"{0}`"" -f $_.FullName) | Out-Null }
      else { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue }
    } catch {}
  }
}
function Remove-Tree([string]$path) {
  if (-not (Test-Path -LiteralPath $path)) { return }
  Write-Host ("DEL {0}" -f $path)
  cmd /c ("rd /s /q `"{0}`"" -f $path) | Out-Null
  Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction SilentlyContinue
}

Show-Free 'BEFORE'
$user = $env:USERPROFILE
$local = $env:LOCALAPPDATA
$roam = $env:APPDATA

# --- Chrome / Edge multi-profile cache only ---
$cacheNames = @(
  'Cache','Code Cache','GPUCache','Service Worker\CacheStorage','Service Worker\ScriptCache',
  'ShaderCache','GrShaderCache','Media Cache','JumpListIconsMostVisited','JumpListIconsRecentClosed',
  'Download Service','blob_storage','VideoDecodeStats'
)
$chromeRoot = Join-Path $local 'Google\Chrome\User Data'
if (Test-Path $chromeRoot) {
  foreach ($n in @('ShaderCache','GrShaderCache','GraphiteDawnCache','GPUPersistentCache','component_crx_cache','extensions_crx_cache','BrowserMetrics','DeferredBrowserMetrics','Crashpad','optimization_guide_model_store','OnDeviceHeadSuggestModel','old_ShaderCache_000','old_ShaderCache_001')) {
    Clear-Dir (Join-Path $chromeRoot $n)
  }
  Get-ChildItem -LiteralPath $chromeRoot -Directory -Force | ForEach-Object {
    foreach ($n in $cacheNames) { Clear-Dir (Join-Path $_.FullName $n) }
  }
}
$edgeRoot = Join-Path $local 'Microsoft\Edge\User Data'
if (Test-Path $edgeRoot) {
  foreach ($n in @('ShaderCache','GrShaderCache','GraphiteDawnCache','component_crx_cache','BrowserMetrics')) {
    Clear-Dir (Join-Path $edgeRoot $n)
  }
  Get-ChildItem -LiteralPath $edgeRoot -Directory -Force | ForEach-Object {
    foreach ($n in $cacheNames) { Clear-Dir (Join-Path $_.FullName $n) }
  }
}

# --- Roblox junk + keep newest Versions ---
$rbx = Join-Path $local 'Roblox'
foreach ($n in @('logs','Downloads','OTAPatchBackups','tmp-capture-storage','rbx-storage','rbx-storage-sc')) {
  Clear-Dir (Join-Path $rbx $n)
}
Remove-Item (Join-Path $rbx 'rbx-storage.db*') -Force -ErrorAction SilentlyContinue
$verRoot = Join-Path $rbx 'Versions'
if (Test-Path $verRoot) {
  $vers = Get-ChildItem $verRoot -Directory -Force | Sort-Object LastWriteTime -Descending
  if ($vers.Count -gt 1) {
    Write-Host ("Keep Roblox version: {0}" -f $vers[0].Name)
    $vers | Select-Object -Skip 1 | ForEach-Object { Remove-Tree $_.FullName }
  }
}

# --- Temps / dev / app caches ---
Clear-Dir $env:TEMP
Clear-Dir 'C:\Windows\Temp'
Clear-Dir (Join-Path $local 'CrashDumps')
Clear-Dir (Join-Path $local 'D3DSCache')
Clear-Dir (Join-Path $local 'npm-cache')
Clear-Dir (Join-Path $local 'pip\Cache')
Clear-Dir (Join-Path $local 'NuGet')
Clear-Dir (Join-Path $user '.nuget\packages')
Clear-Dir (Join-Path $local 'pnpm-cache')
Clear-Dir (Join-Path $local 'pnpm-store')
Clear-Dir (Join-Path $local 'uv')
Clear-Dir (Join-Path $user '.cache')
Clear-Dir (Join-Path $local 'ms-playwright')
Clear-Dir (Join-Path $local 'Package Cache')
Clear-Dir (Join-Path $local 'SquirrelTemp')
Clear-Dir 'C:\ProgramData\Package Cache'
Clear-Dir 'C:\Windows\SoftwareDistribution\Download'
Clear-Dir 'C:\ProgramData\Microsoft\Windows\WER'
Clear-Dir (Join-Path $local 'Microsoft\Windows\INetCache')
Clear-Dir (Join-Path $local 'Microsoft\Windows\WebCache')
Clear-Dir (Join-Path $local 'NVIDIA\GLCache')
Clear-Dir (Join-Path $local 'NVIDIA\DXCache')
Clear-Dir (Join-Path $local 'NVIDIA Corporation\NV_Cache')
Clear-Dir (Join-Path $local 'AMD\DxCache')
Clear-Dir (Join-Path $local 'Steam\htmlcache')
Clear-Dir (Join-Path $roam 'discord\Cache')
Clear-Dir (Join-Path $roam 'discord\Code Cache')
Clear-Dir (Join-Path $roam 'discord\GPUCache')
Clear-Dir (Join-Path $roam 'Code\Cache')
Clear-Dir (Join-Path $roam 'Code\CachedData')
Clear-Dir (Join-Path $roam 'Code\logs')
Clear-Dir (Join-Path $roam 'Cursor\Cache')
Clear-Dir (Join-Path $roam 'Cursor\CachedData')
Clear-Dir (Join-Path $roam 'Cursor\logs')
Clear-Dir (Join-Path $roam 'Zoom\logs')

Remove-Item (Join-Path $local 'Microsoft\Windows\Explorer\thumbcache_*.db') -Force -ErrorAction SilentlyContinue
Clear-RecycleBin -Force -ErrorAction SilentlyContinue
Start-Process powercfg.exe -ArgumentList '/hibernate','off' -Wait -WindowStyle Hidden -ErrorAction SilentlyContinue

Show-Free 'AFTER'
