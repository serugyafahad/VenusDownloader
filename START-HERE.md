# VenusDev — Stage 3 consolidated development workspace

Extract the outer VenusDev folder to Desktop. Close the installed Venus (including the tray). In PowerShell:

```powershell
cd "$env:USERPROFILE\Desktop\VenusDev"
code .
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup-Dev.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Run-Dev.ps1
```

Setup verifies the original runtime files and restores the five missing runtime EXEs from the existing matching Venus installation (default `%LOCALAPPDATA%\Programs\Venus`). It does not modify the installation. If installed elsewhere, pass `-InstalledVenus 'C:\path\to\Venus'`. A hash mismatch stops setup rather than combining incompatible DLLs and EXEs. The original release archive omitted these five EXEs and the launcher; the launcher is not needed for development. No downloads are initiated by this setup.

In VS Code use Terminal > Run Task > Venus: Setup (once), Venus: Run, or Venus: Test. For debugging install the recommended Python and Python Debugger extensions. F5 launches app.py after setup. The original Setup.ps1 and Build.ps1 are retained for reference/release development; use Setup-Dev.ps1 for this workspace. Build.ps1 needs internet, Python 3.13, Zig and pinned upstream artifacts; installer also requires NSIS. Its pinned upstream archive may no longer be available. The release build pipeline has not been run here.

## Data safety
The application uses the existing `%LOCALAPPDATA%\Venus` database, history, settings and checkpoints. Close the installed instance before running the development copy; its existing QLockFile guards simultaneous normal launches. Development and installed copies must not run together. The archive does not include your personal download files or settings. The first launch can recover pending jobs according to existing manager logic. If you wish to avoid traffic, pause queued jobs before closing the installed app. Do not delete legacy partial files.

## What is included
Original source and assets, maintenance fixes, Stage 1 recovery, Stage 2 compatibility/shutdown and Stage 3 transfer list UI (scrolling, search, status filters, progress colors). Original Windows build/installer source, automated tests, documentation, original runtime DLLs and Python packages, runtime integrity manifest and VS Code tasks.

## Verification
41 existing tests were executed in Linux before adding the Windows runtime files: 38 passed; three GUI tests errored because native PySide6 was unavailable. See docs/Consolidated-test-results.txt. Windows launch, PowerShell pipeline and final rendering still need your confirmation. TikTok HTTP 403 and unverified legacy partial-file recovery remain unresolved. No Windows installer or new executable has been built. The original README describes the earlier release and some statements there are superseded by the previous-stage reports.

Historical patch scripts in docs/previous-stages are records only; do not run them against this workspace.
