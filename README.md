# Venus 0.3 · Windows x64 preview

Beyond the noise. Straight to your media.

## Install

Close earlier instances, including any tray icon. Run Venus-Setup.exe from a writable local folder. It installs under your Windows profile, checks the installation, and creates Start menu and desktop shortcuts after the checks succeed. No separate Python, JavaScript runtime or FFmpeg installation is required. This preview is unsigned. Verify your download using the supplied SHA-256 list. Keep Windows protection enabled.

For the portable version use Extract All into a new, short local path, then run Venus.exe inside the Venus directory. Keep the launcher with its entire folder. It starts a private Python runtime. A standalone copy of the small launcher cannot run by itself. The installed version requires no ZIP extraction.

## First use

1. Paste or drag an authorized public URL. Analysis contacts its site and media hosts. Wait for actual format choices before starting. A listing alone does not prove the media server will deliver the file.
2. Choose Video, Audio, MP3 or Extras where offered. Select a row for source quality. Original keeps source streams, merging paired tracks when needed. Other output formats use FFmpeg. Lossless output cannot restore detail lost in the source. Extras can include thumbnails and captions.
3. Click Destination to choose a local folder. The default is Downloads/Venus organized by category. Advanced contains a start delay, optional SHA-256 of the final output and bitrate for applicable formats. Cover and title embedding is available for selected MP3, MP4 and M4A tracks with artwork. Check source and destination when converting.
4. Click Download. For combined, unencrypted live HLS, select Record and then Finish on the active transfer. Cancel discards the staged file. Live recording is experimental. For playlists, select an entry or queue first-listed native qualities for up to 20 eligible items. Batch accepts at most 50 direct HTTPS file links.
5. Under Completed select a file or right-click for actions. Forget removes the record. Delete removes the file after confirmation. Only selected media and document types can be opened directly. Never run a file you do not trust.

Select the logo to collapse or expand navigation. Ctrl+L focuses the URL, Ctrl+B opens batch, Ctrl+D invokes the enabled download action, Ctrl+, opens Settings, and Alt+Left goes back. Disable the welcome screen in Settings. Lightweight mode limits transfers to one and disables previews.

## Offline tools

Choose a local media file in Media tools. Enter start and length in seconds. Zero length uses the rest of the input. Higher video CRF generally reduces file size. Select an optional audio or subtitle track for compatible video output. Use Save frame for JPEG, Verify SHA-256 for integrity, or Convert to write a new file. Use a fresh output name. Failed conversions can leave an incomplete file. Inspect source media before opening it.

## Troubleshooting

Diagnostics tests the extractor locally, creates and inspects a test tone, verifies installed files, and can restore matching runtime files from this release's ZIP. Close other instances first. Files locked by Windows may require a reinstall. A repair saves an adjacent .bak for replaced files. Check extractor version contacts PyPI only on request. No unattended code updates are made.

If setup fails, open %LOCALAPPDATA%\Venus in File Explorer. Review verification.log, launcher.log, startup.log and recovery.log when present. A missing log can mean the runtime could not start. Use the official download you verified, a local folder with free space, and a supported 64-bit Windows installation. Do not disable antivirus. If the program cannot open, reinstall from the verified installer.

A site may deny a signed link, impose rate limits or require authentication. Reanalyze once if a link expired. Protected content, credentials, DRM, paywalls and private sessions are outside scope. Some sites and networks block automated requests. The app does not bypass those restrictions.

## Privacy and limits

No accounts, ad pages or analytics. Clipboard analysis is off by default. When enabled, copied URLs are sent to their sources for analysis. Network previews are enabled and blurred by default, and can be disabled. Filtering is a small starter list and URL rules. It cannot recognize every explicit or unsafe file. The app uses public network addresses, verifies TLS, ignores proxy environment settings and rejects private destinations. Prefer HTTPS. An optional trusted local scanner receives a staged file path and must exit zero on success. Never configure an unknown scanner.

The queue and settings use a local SQLite database in your profile. Pending entries may include unencrypted signed URLs. Completed and cancelled jobs drop source URLs and headers. Settings and completed or cancelled records are imported once from the preceding desktop app if readable. The old database remains untouched. Pending tasks and external scanner paths are not migrated. Uninstall leaves your data and downloads in place.

The default source limit is 4 GiB per track. Increase it under Settings if appropriate. Merging needs space for both inputs and the result. Resumable direct downloads require valid server range responses and a matching validator. Extracted tracks restart on retry. Some conversion steps must finish before cancellation takes effect. Encrypted or byte-range HLS, private media and some segmented variants are unsupported. The desktop preview has no server component.

## Components

CPython 3.13.17, Qt for Python 6.12.1, yt-dlp 2026.12.12, EJS 0.9.0, Deno 2.9.9, FFmpeg and FFprobe from the BtbN win64 GPL shared build. CPython and wheel licenses are under runtime. Qt and Shiboken are dynamically linked and replaceable under applicable LGPLv3 terms. Modification and reverse engineering for debugging library modifications are permitted. See GPL-3, LGPL-3 and DENO-LICENSE.txt. Source locations include https://download.qt.io/archive/qt/6.12/6.12.1/ , https://code.qt.io/cgit/pyside/pyside-setup.git/ , https://github.com/BtbN/FFmpeg-Builds , https://ffmpeg.org/ and https://github.com/denoland/deno/tree/v2.9.9 . Review corresponding source obligations before redistribution.
