$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
py -3.13 -m venv .venv
if ($LASTEXITCODE) { throw 'Install x64 Python 3.13 for development.' }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
& .\.venv\Scripts\python.exe app.py
