param([string]$InstalledVenus = "$env:LOCALAPPDATA\Programs\Venus")
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$manifest = Get-Content .\runtime-manifest.json -Raw | ConvertFrom-Json
$repair = @()
foreach ($entry in $manifest.PSObject.Properties) {
    $dest = Join-Path $PSScriptRoot $entry.Name
    $expected = $entry.Value
    if ((Test-Path -LiteralPath $dest -PathType Leaf) -and ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash -eq $expected)) { continue }
    $src = Join-Path $InstalledVenus $entry.Name
    if (!(Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing matching runtime input: $src. Keep your original Venus installation, or specify -InstalledVenus." }
    if ((Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash -ne $expected) { throw "Runtime hash mismatch: $src. No runtime files copied. Use the original matching Venus installation." }
    $repair += [pscustomobject]@{Source=$src; Destination=$dest; Hash=$expected}
}
foreach ($item in $repair) {
    New-Item -ItemType Directory -Path (Split-Path $item.Destination) -Force | Out-Null
    Copy-Item -LiteralPath $item.Source -Destination $item.Destination -Force
    if ((Get-FileHash -LiteralPath $item.Destination -Algorithm SHA256).Hash -ne $item.Hash) { throw "Copy integrity failed: $($item.Destination)" }
}
& .\runtime\python.exe -c "import PySide6, yt_dlp, PIL, bs4; print('Python imports OK')"
if ($LASTEXITCODE -ne 0) { throw 'Python runtime check failed.' }
foreach ($name in @('ffmpeg','ffprobe','deno')) {
    $flag = if ($name -eq 'deno') {'--version'} else {'-version'}
    $versionOutput = & ".\runtime\bin\$name.exe" $flag
    $exitCode = $LASTEXITCODE
    $versionOutput | Select-Object -First 1
    if ($exitCode -ne 0) { throw "$name failed verification (exit code $exitCode)." }
}
Write-Host "Development runtime ready. Run .\Run-Dev.ps1 or use VS Code task Venus: Run." -ForegroundColor Green
