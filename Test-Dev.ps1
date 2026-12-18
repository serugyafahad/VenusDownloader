$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .\runtime\python.exe)) { throw 'Run Setup-Dev.ps1 first.' }
$env:PATH = "$PSScriptRoot\runtime\bin;$env:PATH"
$env:QT_PLUGIN_PATH = "$PSScriptRoot\runtime\PySide6\plugins"
$env:QT_QPA_PLATFORM = 'offscreen'
& .\runtime\python.exe -m compileall -q -l .
if ($LASTEXITCODE -ne 0) { throw 'Source syntax check failed.' }
& .\runtime\python.exe -m unittest discover -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Review terminal output.' }
