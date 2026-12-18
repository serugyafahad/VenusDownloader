param([string]$InstallDir = "$env:LOCALAPPDATA\Programs\Venus")
$ErrorActionPreference = 'Stop'
if (Get-Process Venus -ErrorAction SilentlyContinue) { throw 'Close Venus completely before applying the patch.' }
$root = (Resolve-Path -LiteralPath $InstallDir).Path
$running = Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase) }
if ($running) { $running | Select-Object ProcessId, Name, ExecutablePath | Format-Table -AutoSize | Out-Host; throw 'Venus runtime is still running. Finish media processing and exit Venus from the system tray before applying the patch.' }
$manifestPath = Join-Path $root 'manifest.json'
if (!(Test-Path (Join-Path $root 'Venus.exe')) -or !(Test-Path $manifestPath)) { throw 'Choose the existing Venus installation folder.' }
$plan = Get-Content -Raw (Join-Path $PSScriptRoot 'PATCH-HASHES.json') | ConvertFrom-Json
$manifest = Get-Content -Raw $manifestPath | ConvertFrom-Json
foreach ($item in $plan.PSObject.Properties) {
    $name = $item.Name; $old = Join-Path $root $name; $new = Join-Path $PSScriptRoot $name
    $hash = (Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -notin $item.Value.allowed -and $hash -ne $item.Value.new) { throw "Unknown installed version of $name. No files changed. Send the latest source." }
    if ((Get-FileHash -LiteralPath $new -Algorithm SHA256).Hash.ToLowerInvariant() -ne $item.Value.new) { throw "Patch integrity check failed: $name" }
    if (!$manifest.PSObject.Properties[$name]) { throw "Manifest missing $name" }
}
$backup = Join-Path $env:LOCALAPPDATA ('Venus-Patch-Backup-' + [guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $backup | Out-Null
Copy-Item -LiteralPath $manifestPath -Destination $backup
foreach ($item in $plan.PSObject.Properties) { Copy-Item -LiteralPath (Join-Path $root $item.Name) -Destination $backup }
try {
    foreach ($item in $plan.PSObject.Properties) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $item.Name) -Destination (Join-Path $root $item.Name) -Force
        $manifest.PSObject.Properties[$item.Name].Value = $item.Value.new
    }
    $json = $manifest | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($manifestPath, $json, (New-Object System.Text.UTF8Encoding($false)))
} catch {
    foreach ($item in $plan.PSObject.Properties) { Copy-Item -LiteralPath (Join-Path $backup $item.Name) -Destination $root -Force }
    Copy-Item -LiteralPath (Join-Path $backup 'manifest.json') -Destination $root -Force
    throw
}
Write-Host "Stage 2 patch installed. Backup: $backup"
Write-Host 'No download data or user settings were modified. Launch Venus normally.'
