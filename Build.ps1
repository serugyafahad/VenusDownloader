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
$ffmpegSource = Join-Path $PSScriptRoot 'third_party_sources\ffmpeg'
New-Item -ItemType Directory -Force $ffmpegSource | Out-Null
Invoke-Checked $py @('windows\media_runtime.py')

# Preserve the exact configure options reported by the pinned FFmpeg executable.
$ffmpeg = (Resolve-Path '.\portable\runtime\bin\ffmpeg.exe').Path
$buildConfigStdout = Join-Path $env:TEMP 'venus-ffmpeg-buildconf.stdout.txt'
$buildConfigStderr = Join-Path $env:TEMP 'venus-ffmpeg-buildconf.stderr.txt'
$buildConfigProcess = Start-Process -FilePath $ffmpeg -ArgumentList '-buildconf' -Wait -PassThru -NoNewWindow -RedirectStandardOutput $buildConfigStdout -RedirectStandardError $buildConfigStderr
if (Test-Path $buildConfigStdout) { Get-Content $buildConfigStdout | Out-File (Join-Path $ffmpegSource 'build-config.txt') -Append -Encoding utf8 }
if (Test-Path $buildConfigStderr) { Get-Content $buildConfigStderr | Out-File (Join-Path $ffmpegSource 'build-config.txt') -Append -Encoding utf8 }
Remove-Item $buildConfigStdout,$buildConfigStderr -Force -ErrorAction SilentlyContinue
if ($buildConfigProcess.ExitCode -ne 0) { throw "Could not record the pinned FFmpeg build configuration (exit code $($buildConfigProcess.ExitCode))." }

# Fail closed: the pinned FFmpeg input is a GPL shared build. Do not create
# redistributable packages until its exact corresponding source and build inputs
# have been assembled and reviewed in this directory.
$requiredFfmpegSourceFiles = @(
    'SOURCE-AND-BUILD-MANIFEST.md',
    'ffmpeg-source.tar.xz',
    'build-source.tar.gz',
    'build-config.txt',
    'COPYING.GPLv2',
    'COPYING.LGPLv2.1',
    'dependency-sources\dependency-cache.tar.gz'
)
foreach ($required in $requiredFfmpegSourceFiles) {
    if (-not (Test-Path (Join-Path $ffmpegSource $required) -PathType Leaf)) {
        throw "Redistribution blocked: missing third_party_sources\ffmpeg\$required. Assemble the complete corresponding source for the exact pinned GPL FFmpeg build before packaging."
    }
}
if (-not (Test-Path (Join-Path $ffmpegSource 'dependency-sources') -PathType Container)) {
    throw 'Redistribution blocked: include the corresponding source for all enabled FFmpeg external dependencies in third_party_sources\ffmpeg\dependency-sources.'
}
Copy-Item assets portable -Recurse
Copy-Item third_party_sources portable -Recurse
Copy-Item welcome.py,smoke.py,diagnostics.py,updater.py,storage.py,streams.py,DENO-LICENSE.txt,app.py,adapters.py,manager.py,guard.py,processing.py,ui.py,domains.txt,README.md,LICENSE,THIRD-PARTY-NOTICES.md,LICENSING-STATUS.md,GPL-2.0,GPL-3,LGPL-2.1,LGPL-3 portable
Invoke-Checked $py @('windows\audit.py','portable','--create')
Invoke-Checked '.\portable\runtime\python.exe' @('-I','portable\smoke.py')
if (Test-Path Venus-Portable.zip) { Move-Item Venus-Portable.zip ('Pinned-runtime-' + [guid]::NewGuid().ToString() + '.zip') }
Invoke-Checked $py @('windows\portable.py')
$nsis = Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe'
if (-not (Test-Path $nsis)) {
    $command = Get-Command makensis.exe -ErrorAction SilentlyContinue
    if ($command) { $nsis = $command.Source }
}
if (-not (Test-Path $nsis)) {
    throw 'NSIS 3 is required. Install NSIS, then rerun Build.ps1 to produce Venus-Setup.exe.'
}
Invoke-Checked $nsis @('windows\installer.nsi')
