$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
foreach ($name in @('runtime\python.exe','runtime\pythonw.exe','runtime\bin\ffmpeg.exe','runtime\bin\ffprobe.exe','runtime\bin\deno.exe')) {
    if (!(Test-Path -LiteralPath $name -PathType Leaf)) { throw 'Run Setup-Dev.ps1 first.' }
}
& .\runtime\python.exe .\app.py
if ($LASTEXITCODE -ne 0) { throw "Venus exited with code $LASTEXITCODE" }
