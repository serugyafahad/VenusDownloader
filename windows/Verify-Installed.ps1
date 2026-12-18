param([string]$Root = "$env:LOCALAPPDATA\Programs\Venus")
$ErrorActionPreference='Stop'
$python=Join-Path $Root 'runtime\python.exe'
$smoke=Join-Path $Root 'smoke.py'
& $python -I $smoke
$rc=$LASTEXITCODE
Get-Content "$env:LOCALAPPDATA\Venus\verification.log"
if ($rc -ne 0) { throw "Runtime checks failed ($rc)" }
$launched=Start-Process -FilePath (Join-Path $Root 'Venus.exe') -WorkingDirectory $env:TEMP -PassThru
Start-Sleep -Seconds 8
$launched.Refresh()
if ($launched.HasExited) { throw "Launcher exited with code $($launched.ExitCode). Check existing instances and logs." }
$window=Get-Process -Name pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $Root 'runtime\pythonw.exe') -and $_.MainWindowTitle -eq 'Venus' }
if (-not $window) { throw 'No visible main window detected yet. Inspect startup.log and launcher.log.' }
Write-Output 'Venus main window detected. Leave it open to test a public file.'
