# Venus 0.3.0 • release audit and technical notes

## Why the old launcher failed

The earlier 0.2 installer and portable archive were retrieved again. Their SHA-256 values matched the published checksums. After extraction both contained 16 runtime executables or libraries without a valid Windows MZ header. In the installer, 13 of these files contained only zero bytes. Among them were python.exe and pythonw.exe. The broken pythonw.exe was 104,160 bytes, SHA-256 d0a77b86d59ced1506471cddeac10e732a4ff72feec6056fc1e4bcbb58bfe50d. The new one from the verified Python distribution has SHA-256 9c1437a2e692e9ec9d8b9eb0fd8a6432f8376510ac81b174437ad6a216c2c84b.

The old launcher mapped every CreateProcessW failure to the same extraction warning. The defective runtime prevents normal launch even with proper extraction. The exact Windows error on the affected PC was never recorded. The original source of the zeroed bytes is unknown. There is no evidence of user error or antivirus interference. The important process failure was that the previous build reused unvalidated binaries and checked only container integrity. A valid ZIP or installer CRC cannot establish that the original binaries work.

The original source and release were left untouched. A copy of the original source was checked against its archive before changes. The new package uses fresh dependencies and does not depend on the previous installation. Never copy the previous runtime into Venus.

## Changes and status

| Area | Finding and correction | Evidence or limit |
|---|---|---|
| Launcher and paths | windows/start.c resolves the executable directory, quotes absolute Unicode paths, checks key files and records Win32 error codes. windows/app.rc embeds the icon and version. | Implemented. x64 PE and version resources inspected. Windows execution unverified. Very long paths still depend on Windows and filesystem limits. |
| Runtime | windows/audit.py checks required paths, x64 headers and hashes. Windows setup runs smoke.py before creating shortcuts. | Packaging verified by extraction. Installer behavior unverified on Windows. |
| Welcome | app.py takes a per-user session lock before opening welcome.py. A single timer reveals the workspace after approximately 4.3 seconds. Settings can skip it. | One welcome and one main window observed in the offscreen test. Cross-process behavior on Windows pending. |
| Analysis | Earlier extractor disabled JS and skipped segmented streams. adapters.py uses yt-dlp, EJS and Deno, public HTTP routing, normalized URLs, live/replay labels and source metadata. Late callbacks are ignored. | Replay metadata observed through an environment-only proxy. Site delivery is network-dependent. Static pages may have no thumbnail or creator. |
| Transfers | manager.py and streams.py coordinate persistent queued, active, paused, cancelled, completed and failed records. Processing is an active subphase. Bad inputs and unverified media cannot complete. | Local server integration passed for direct MP4/MP3, HLS, DASH, and two-track merging. Recovery, size limits and checksum rejection tested. Live streams and extended pause remain partial. |
| Interface | ui.py hides controls until a successful analysis, restricts formats by content type, shows conditional bitrate and provides context actions, shortcuts and navigation history. | All 11 pages and five themes exercised on Linux. No formal screen-reader, high-DPI or animation audit. |
| Media tools | processing.py queues FFmpeg conversions, uses output time for local conversion progress, extracts JPEG frames and verifies media with FFprobe. | Core conversion and frame tests passed. Cover embedding, all codec combinations and cancellation during conversion unverified. Indeterminate progress where duration is unavailable. |
| Data | storage.py uses first-run migration and SQLite integrity checks. Active legacy jobs and scanner paths are excluded. Damaged database preserved. | Synthetic migration and corruption tests passed. User-specific history untested. |
| Diagnostics | diagnostics.py reports tools, trust store, OS, connectivity hint, storage and errors. The repair action accepts a matching local ZIP and checks files against the release manifest. | Media test, extractor routing and redaction verified. Version check, repair of locked files and notification tray behavior unverified. Trust-store count does not certify an external host. |
| Privacy | guard.py checks public addresses and redirects, limits filenames and applies domains.txt and custom rules. No ad pages, registration or automatic downloads of updates. | Tested selected blocked addresses and redirects. Partial protection only. No comprehensive filtering feed or malware guarantee. No user-configurable proxy. |
| Other platforms | Android adaptive assets are included. | Android application, backend and web deployment deferred. No new APK or hosted service. |

## Website matrix

| Source | Current evidence |
|---|---|
| YouTube replay mxa-UtfD0zE | 23 options across media and extras, 6,515 seconds, creator Phaneroo Ministries International. 720p MP4 pair approximately 588 MiB. HTTP 403 from the environment's gateway for the media sample. End-to-end download blocked here. |
| YouTube watch, Shorts, share links | URL normalization tested. Public access, geographic availability and download delivery are not guaranteed. |
| Upcoming and active broadcasts | Fixture classification and stopping a controlled HLS stream tested. No real live channel recorded. |
| Public direct media | Real local file responses transferred and checked. Static HTML, interrupted transfers and queue tests passed. |
| Playlists and captions | Fixture metadata, individual selection and bounded queue implementation. Public multi-item downloads unverified. |
| Facebook, Instagram, TikTok, X, Reddit, Vimeo, Dailymotion, SoundCloud, Pinterest, Internet Archive | Extractor routes implemented. No successful live delivery certified. |
| Podcasts and educational sites | Direct media, supported extractors and static-resource discovery only. Site-by-site verification pending. |
| Authentication, private accounts, DRM, protected or encrypted streams | Unsupported. No access-control bypass. |

## Test record

28 tests passed with Python 3.12 on Linux. See TESTS.txt for names and output. Tests use controlled HTTP endpoints, synthetic local audio/video, fixture metadata, real FFmpeg/FFprobe, and the offscreen Qt platform. A separate source-level smoke run loaded Qt and extractor routing, produced and probed a tone and started Linux Deno 2.9.9. Live replay analysis used the required network proxy in a temporary harness because this environment cannot dial public hosts directly. The harness and proxy settings are not shipped.

Commands used included the following, with build folder names shortened for clarity.

~~~sh
python -m unittest -v
QT_QPA_PLATFORM=offscreen python smoke.py
python -m ziglang cc -target x86_64-windows-gnu -Os -s -Wl,--subsystem,windows windows/start.c windows/app.rc -o portable/Venus.exe
python windows/audit.py portable --create
python windows/portable.py
makensis windows/installer.nsi
7zz x Venus-Setup.exe
python windows/audit.py "extracted application folder"
sha256sum Venus-Setup.exe Venus-Portable.zip
~~~

Before packaging, 1,482 runtime files matched the original Python, wheel, Deno and FFmpeg archives. The deliberate python313._pth change adds the parent application directory. The installer and portable ZIP were each extracted to a path containing spaces and Ω. All 1,510 application payload files matched the build manifest. All 87 application PE files passed x64 header checks. The NSIS installer uses a separate 32-bit helper which matched the compiler distribution. The installer and ZIP were retrieved again and both matched the build byte for byte. This validates distribution integrity but does not run the Windows loader or prove codec or OS compatibility.

## Windows acceptance steps still required

The host is Linux, no Windows machine is attached, and this environment denies the Unix-domain sockets required by Wine. No native Windows installation, launch, uninstallation or packaged online transfer has been verified. No public release signing identity was provided. Treat this as an unsigned preview.

On a clean Windows x64 user account, run Venus-Setup.exe. Setup should finish without an error and create shortcuts. Open the Start menu shortcut once, observe one welcome screen and a working main window, then quit including the tray icon. The optional verification script below restarts the installed app from a different directory after checking the runtime.

~~~powershell
.\windows\Verify-Installed.ps1
Get-Content "$env:LOCALAPPDATA\Venus\verification.log"
~~~

Use a known authorized MP4 link, confirm a format and download. Compare the result with the publisher's checksum. Select MP3 for a second transfer and verify the saved tracks. Test a new portable extraction in a folder containing spaces and non-ASCII characters. Quit and relaunch, inspect history, try an interruption and resume, then uninstall through Windows Settings. Downloads and profile data should remain intact.

## Build and roadmap

Development uses Python 3.13 x64, pip and the dependencies in requirements.txt. Put FFmpeg, FFprobe and Deno on PATH for source testing. Run Setup.ps1 for development or Build.ps1 to build from an empty staging directory. NSIS 3 is required for the installer. Use the matching Venus-Portable.zip alongside Build.ps1 to supply the pinned media tools when the upstream daily FFmpeg URL changes. The script verifies its digest and moves it to a unique backup name before creating the output. Windows build automation has not been executed on Windows. Release binaries were cross-built with Zig 0.13, NSIS 3.08 and Windows wheels. The Python, FFmpeg and Deno input digests are pinned in build scripts. To regenerate graphics use Pillow and CairoSVG with windows/art.py. The exported assets are included.

Next priorities are Windows clean-machine acceptance and signing, per-site public delivery tests under an authorized network, live recording resilience, maintained filtering lists, larger playlist handling, tested upgrade rollback and memory testing on an 8 GB PC. Mobile and server work follow Windows acceptance.
