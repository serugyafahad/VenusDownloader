# Venus — Start here (Windows / VS Code)

This guide matches the files currently committed to main. The source identifies the application as **Venus 0.3.0**. The Stage 1 / Stage 2 / Stage 3 labels in the historical records describe development phases; they are not application version numbers.

## 1. Get the repository

For a new workspace:

```powershell
Set-Location "$env:USERPROFILE\Desktop"
git clone https://github.com/serugyafahad/VenusDownloader.git
Set-Location .\VenusDownloader
code .
```

For an existing clone:

```powershell
Set-Location "$env:USERPROFILE\Desktop\VenusDownloader"
git pull --ff-only origin main
code .
```

If your folder is named VenusDev, use its actual path instead. Do not initialize a second repository inside an existing Git clone.

## 2. Keep the installed application safe

Before running the development copy:

1. Close the installed Venus application, including its notification-area / tray instance.
2. Keep the installed Venus folder available. The development runtime may need matching files from it.
3. Do not delete your existing Venus profile, database, download history or partial files.

The installed and development copies share the per-user data directory, normally %LOCALAPPDATA%\Venus. The application uses a single-instance lock. Do not run both copies at once.

## 3. Prepare the development runtime

Open PowerShell in the repository root and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup-Dev.ps1
```

By default, the script checks the existing installation at:

```text
%LOCALAPPDATA%\Programs\Venus
```

It validates files against runtime-manifest.json, restores only missing or mismatched runtime files from that matching installation, verifies the copied hashes, imports the Python dependencies and checks FFmpeg, FFprobe and Deno. The script does not download arbitrary replacement binaries.

If Venus is installed elsewhere, pass its actual directory:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup-Dev.ps1 -InstalledVenus "D:\Apps\Venus"
```

If the required source file is missing or its SHA-256 does not match the manifest, setup stops. Do not bypass the check or mix files from a different Venus release. Restore the matching original installation or obtain the matching trusted runtime package first.

## 4. Run Venus

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Run-Dev.ps1
```

The script checks for the bundled Python, Pythonw, FFmpeg, FFprobe and Deno files before launching app.py.

In VS Code, use **Terminal → Run Task**:

- **Venus: Setup** — prepare and verify the development runtime.
- **Venus: Run** — launch the application.
- **Venus: Test** — compile Python sources and run unittest discovery.

F5 uses the configured Python debugger and launches app.py after the workspace has been prepared.

## 5. Run tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Test-Dev.ps1
```

The script uses the bundled runtime, compiles the source and runs python -m unittest discover -v. A test run must be judged by its actual output and exit code.

The repository's committed consolidated test record contains 41 tests: 38 passed and 3 GUI tests errored because PySide6 was unavailable in the Linux test environment. This is historical evidence, not a claim that the current Windows test suite has passed. See [Consolidated test results](docs/Consolidated-test-results.txt).

## 6. Build notes

Build.ps1 is the release packaging pipeline, not the normal development launcher. It requires:

- Windows x64 and Python 3.13 (the script pins Python 3.13.17 for its embedded runtime).
- Internet access for pinned upstream build inputs.
- Zig 0.13.0 for the Windows launcher.
- NSIS 3 for the installer.
- Sufficient disk space for the embedded Python, packages, media tools and staging folders.

The build script checks a pinned Python archive digest and creates portable and installer outputs. The historical audit says the release artifacts were assembled and integrity-checked in a non-Windows build environment, but native Windows install, launch, upgrade and uninstall acceptance has not been completed. Treat build output as unverified until tested on a clean Windows x64 machine.

Do not assume the build is complete merely because Build.ps1 exists. Check its exit code, inspect the generated manifest and run the Windows acceptance steps in [the current status report](docs/CURRENT-STATUS.md).

## 7. Data and troubleshooting

User data normally lives under:

```text
%LOCALAPPDATA%\Venus
```

The database stores settings, queue entries and history. Pending entries may contain signed URLs until completion or cancellation. Uninstall is designed to leave profile data and downloaded media in place.

When startup or recovery fails, inspect the available logs in the Venus profile, including:

- startup.log
- verification.log
- launcher.log
- recovery.log

A missing log does not prove the app started successfully; the runtime may have failed before logging initialized. Keep Windows Defender and other security protections enabled.

## 8. Current feature limits

The current Home discovery panel is a YouTube search feed that requests up to 12 results per refresh and refreshes every five minutes while Home is active and online. It has five fixed topic chips. It does **not** yet have infinite scrolling, progressive pagination, a dedicated Search Results page, a true Recently uploaded sort, or a multi-provider discovery engine.

The downloader has extractor routes for several public sites, but route presence is not proof of successful media delivery. Live per-site tests remain pending. Direct HTTP resume requires valid range support and a matching validator; extracted media tracks may restart on retry. DRM, private content, authentication bypass and paywalls are unsupported.

See [docs/CURRENT-STATUS.md](docs/CURRENT-STATUS.md) before describing any feature as complete.

## 9. Historical records

- [CHANGELOG.md](CHANGELOG.md) — chronological summary.
- [PROJECT-TIMELINE.md](docs/PROJECT-TIMELINE.md) — evidence and phase order.
- [previous-stages](docs/previous-stages/) — historical reports, patch notes and test outputs. These are retained as records; do not execute old patch scripts against the current workspace.
