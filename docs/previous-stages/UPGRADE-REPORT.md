# Venus 0.3 — maintenance patch and continuation handoff

This is a source-only maintenance patch, not a new Windows release. Original branding, assets, welcome window and application architecture are retained. No original archive files were changed. Do not overlay these files onto the existing portable release: its manifest will no longer match. Rebuild from source.

## Verified work
Original suite: 25 passed, 3 blocked by unavailable Linux PySide6. Patched suite: 30 passed, 3 blocked by the same missing Qt dependency. Five new regression tests passed. Python syntax compilation passed. Tests used Linux Python 3.13, local FFmpeg/FFprobe and pure Python extractor dependencies recovered from the supplied archive. No live third-party site, Windows installer, Android package or hosted web service was verified.

## Changes
- adapters.py: direct media URLs no longer import yt-dlp before routing to direct handling. Other extractor routes remain intact.
- manager.py: validate resumed Content-Range boundaries and length; persist recovery of interrupted jobs and clear stale stop/finish flags; reject symbolic links in staging; redact errors even when a retry is scheduled.
- guard.py: close connections on failed requests and redirects, reject redirects without Location, correctly convert POST redirects to GET where applicable. Existing private-network and content controls retained.
- ui.py: use bundled-runtime-aware FFmpeg detection rather than PATH-only checks; no visual redesign. Qt execution still unverified.
- test_upgrade.py: five regression tests covering direct routing, restart recovery, invalid ranges and redirects.

## Remaining phases / acceptance gates
1. Foundation: run full suite on Windows with pinned dependencies, run smoke and installed verification, check single welcome window and real authorized downloads.
2. Extractors: verify supported sites with permitted fixtures; diagnose real service restrictions without bypassing access controls. Evaluate stale signed stream URL recovery, format negotiation and active-live handling.
3. Transfers: test retry and pause during segmented transfers, cancellation during FFmpeg processing, crash during publish, destination changes and concurrent queues. Implement bounded cancellation and shutdown without losing history.
4. UI: preserve existing design; run real Qt tests, keyboard and DPI/accessibility checks, validate bundled FFmpeg detection and all actions.
5. Media: test every advertised codec/container combination, cancellation and artwork/subtitle processing. Existing local conversion and frame tests passed.
6. Security: audit redirect paths, extractor transports, persistent URLs and logs, stage-file race conditions and filtering coverage. No claim of complete adult or malware detection.
7. Windows: original upload intentionally omits six executables. Obtain original full pinned portable archive or matching trusted build inputs. Run Build.ps1 from a fresh source tree. Original media_runtime.py pins a rotating FFmpeg URL, so a matching archived input is required if upstream changed. Verify installer and portable build on Windows. Do not disable antivirus, change hashes to accept unknown binaries, or ship stale manifest.
8. Android/web: not implemented; design platform-specific runtime, permissions and secure network boundary before shipping. Existing Android logo assets are not an APK. Do not expose arbitrary URL fetch endpoint to public internet.

## Windows commands (not executed here)
From the extracted source directory in PowerShell, with Python 3.13 x64 and trusted media tools available:

```powershell
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m unittest discover -v
& .\.venv\Scripts\python.exe smoke.py
& .\.venv\Scripts\python.exe app.py
# After source validation, supply pinned build inputs and NSIS:
.\Build.ps1
# After installation and with the app closed:
.\windows\Verify-Installed.ps1
```

See UPGRADE-TESTS.txt for actual test output. Original REPORT.md and TESTS.txt remain historical upstream evidence, not fresh test results.
