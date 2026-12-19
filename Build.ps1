$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Checked {
    param([string]$Tool,[string[]]$Parameters)
    & $Tool @Parameters
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed with code $LASTEXITCODE" }
}
if (Test-Path portable) { throw 'Move the previous portable folder before building.' }
Invoke-Checked py @('-3.13','-m','venv','.venv')
$py = '.\.venv\Scripts\python.exe'
Invoke-Checked $py @('-m','pip','install','-r','requirements.txt','ziglang==0.13.0')
Invoke-Checked $py @('-m','unittest','-v')
Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip' -OutFile runtime.zip
if ((Get-FileHash runtime.zip).Hash -ne '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38') { throw 'Unexpected Python archive' }
Expand-Archive runtime.zip portable\runtime
Invoke-Checked $py @('-m','pip','install','--only-binary=:all:','--target','portable\runtime','-r','requirements.txt')
Invoke-Checked $py @('windows\trim.py','portable')
Invoke-Checked $py @('-m','ziglang','cc','-target','x86_64-windows-gnu','-Os','-s','-Wl,--subsystem,windows','windows\start.c','windows\app.rc','-o','portable\Venus.exe')
Invoke-Checked $py @('windows\media_runtime.py')
Copy-Item assets portable -Recurse
Copy-Item welcome.py,smoke.py,diagnostics.py,storage.py,streams.py,DENO-LICENSE.txt,app.py,adapters.py,manager.py,guard.py,processing.py,ui.py,domains.txt,README.md,LICENSE,THIRD-PARTY-NOTICES.md,LICENSING-STATUS.md,GPL-2.0,GPL-3,LGPL-3 portable
Invoke-Checked $py @('windows\audit.py','portable','--create')
Invoke-Checked '.\portable\runtime\python.exe' @('-I','portable\smoke.py')
if (Test-Path Venus-Portable.zip) { Move-Item Venus-Portable.zip ('Pinned-runtime-' + [guid]::NewGuid().ToString() + '.zip') }
Invoke-Checked $py @('windows\portable.py')
$nsis = Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe'
if (Get-Command makensis.exe -ErrorAction SilentlyContinue) { $nsis='makensis.exe' }
if (Test-Path $nsis) { Invoke-Checked $nsis @('windows\installer.nsi') }
elseif ($nsis -eq 'makensis.exe') { Invoke-Checked $nsis @('windows\installer.nsi') }
else { Write-Warning 'Install NSIS 3 and run makensis.exe windows\installer.nsi for the installer.' }
