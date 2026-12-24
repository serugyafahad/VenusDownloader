# Venus 0.3.0 — Windows x64 desktop preview

> Beyond the noise. Straight to your media.

Venus is a Windows-first desktop media downloader built with Python, PySide6, yt-dlp, FFmpeg and a local SQLite store. It analyzes authorized public media URLs, offers available formats, manages transfers, and provides local media tools. The current source, UI, diagnostics and installer metadata identify this repository build as **0.3.0**.

**Project status:** preview / development snapshot. This repository is not yet a verified production release. See [Current project status](docs/CURRENT-STATUS.md) and the [project timeline](docs/PROJECT-TIMELINE.md).

## Screenshots

The following images are captured from the current desktop application:

| Welcome | Home workspace |
|---|---|
| ![Venus welcome screen](docs/Venus-Welcome.png) | ![Venus home workspace](docs/Venus-Home.png) |

These images document the preview UI; they are not evidence that every download provider or packaging workflow has passed end-to-end testing.


## What is in this repository

- PySide6 desktop application with Venus branding, welcome screen and light/dark theme support.
- URL analysis using yt-dlp, yt-dlp-ejs and Deno where available.
- Direct public media URL handling and static-page resource discovery.
- Video, audio, MP3, extras and file format selection where the source exposes them.
- Persistent queue, active transfers, completed history and local media management.
- Direct HTTP resume when the server provides valid byte-range responses and a matching validator.
- FFmpeg/FFprobe-based conversion, merging, frame extraction and media verification.
- Local SQLite settings, job history and migration support.
- Diagnostics, runtime integrity checks, public-address and redirect validation.
- Windows portable and installer build scripts, plus VS Code development tasks.

The app is designed for public, authorized media. It does not bypass DRM, paywalls, private sessions, login requirements or provider access controls.

## Home feed and search: repair-branch behavior

The repair branch adds a progressive YouTube Home feed:

- Loads results in **12-item pages** as the user scrolls near the bottom.
- Appends new cards in place and suppresses duplicate video IDs.
- Resets the feed when the category or query changes; failed page loads retain already displayed cards.
- Refreshes the active Home feed every **five minutes**.
- Stops after a bounded maximum of 1,000 requested results per query. This is not an unlimited feed and does not use YouTube continuation tokens.
- The search field reruns a YouTube query from Home. There is still no separate paginated Search Results page or guaranteed upload-date ordering.

The five category chips remain **For you, Music, Sports, Education and Technology**, mapped to fixed search phrases. Provider result caps, ranking and availability still apply. The progressive feed is not a guarantee of exhaustive discovery.

## Download workflow

1. Paste or drag an authorized public media URL into the URL field, or use Batch for eligible direct HTTPS links.
2. Select **Analyze** and wait for actual format choices. Metadata extraction alone does not guarantee that the media host will deliver the file.
3. Choose Video, Audio, MP3, Extras or Files where applicable. **Original** preserves source streams; other output formats use FFmpeg.
4. Choose a destination and optional advanced settings.
5. Start the download. Monitor it in Active downloads, Queue, My files or History.
6. Use the completed-item context menu for supported file actions.

Additional limits and behavior:

- Playlist selection / queueing is bounded to 20 eligible items.
- Batch accepts up to 50 direct HTTPS file links.
- The default source limit is 4 GiB per track; it can be changed in Settings.
- Direct HTTP resume requires valid range responses and a matching validator.
- Extracted tracks can restart on retry. Do not assume every website or segmented format can resume.
- Live HLS recording is experimental and limited to supported unencrypted streams.
- Merging needs temporary space for source tracks and the output file.

## Website compatibility

The adapter first uses the installed yt-dlp extractor registry (including its generic extractor) for public media pages, then falls back to direct files and static HTML resources. A curated list of common sites is displayed in the UI, but it is not intended to be an allowlist of all supported extractors.

**Broad extractor coverage is not a promise that every website works.** Live delivery depends on the site, media host, network, account state, URL expiry, rate limits, JavaScript challenges and extractor support. The project audit records a YouTube sample whose metadata could be read but whose media request received HTTP 403 from the test environment gateway. Site-by-site end-to-end verification remains outstanding.

Authentication-required content, private accounts, DRM, paywalls, encrypted streams and access-control bypass are outside scope. Some HLS/DASH variants and site-specific media representations are unsupported.

## Install and run

### Existing Windows installation

Run the supplied Venus installer from a writable local folder. The installer is unsigned. Verify the release checksum if one is supplied, keep Windows security enabled, and do not run files from an untrusted source.

### Portable build

Extract the complete portable archive into a new, short local folder. Run Venus.exe inside the extracted Venus directory and keep the launcher with the rest of that folder. The launcher depends on the bundled runtime and cannot be copied out on its own.

### Development workspace

See [START-HERE.md](START-HERE.md) for the VS Code and PowerShell workflow. In brief:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup-Dev.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Run-Dev.ps1
```

The development setup verifies the runtime manifest and can restore missing matching runtime files from the existing Venus installation. It does not download or substitute arbitrary binaries. Keep the installed application closed while running the development copy because both use the same per-user data and lock.

## Application updates

The application header includes an **Update** button that checks the official GitHub
stable-release channel without blocking the interface. If a newer stable release is
available, Venus opens the official release page or its verified Windows installer
asset in the browser. The user chooses whether to download and install it.

This first update workflow does not silently replace running application files.
Close Venus before running a downloaded installer. A missing GitHub release is
reported as such; it is not presented as an up-to-date result. Extractor updates
remain separate from full Venus application updates.

## Tests and verification

The committed consolidated test log records **41 tests: 38 passed and 3 errored**. The three errors are GUI tests that could not import PySide6 in the Linux test environment (test_ui, test_widgets and test_gui_launch). This is not a clean all-green test run.

That consolidated log is historical. Current CI runs on Windows and Linux; both workflows install FFmpeg for media-dependent regression coverage before reporting results. Check the repository's Actions page for the latest run rather than treating the historical log as the current test result.

The recorded tests cover local HTTP transfers, range handling, stream processing, queue recovery, URL guards, media conversion, database migration and diagnostics. They do not certify every third-party website or Windows behavior.

Not yet verified on a native Windows machine:

- Development setup and run scripts.
- Full GUI behavior, DPI and accessibility.
- Installer launch, upgrade, uninstall and clean-machine behavior.
- Final portable package and installer.
- Real site-by-site downloads and long-running resume.
- Windows shutdown and recovery under actual interruptions.

Run the current suite with:

```powershell
.\Test-Dev.ps1
```

See [docs/Consolidated-test-results.txt](docs/Consolidated-test-results.txt) for the exact recorded output.

## Security and privacy

- Venus has no in-app ad pages, registration or analytics.
- Website shortcut buttons open third-party sites externally; those sites may show their own advertising.
- Clipboard analysis is off by default.
- Preview thumbnails are privacy-blurred by default when the preview setting is enabled; preview and content filtering are separate controls.
- Filtering uses a small starter list and URL rules. It is not a complete adult-content or malware detector.
- Network requests validate public destinations and redirects, use TLS verification, and ignore proxy environment settings.
- Pending queue entries can contain signed URLs locally until completion or cancellation. Completed and cancelled jobs drop source URLs and headers.
- The local database and downloads are kept in the user's profile and are not removed by uninstall.

Never download or open content unless you have the right to access it. Never run an unknown downloaded file.

## Licensing

Original Venus source and project documentation are licensed under MIT; bundled dependencies and runtime binaries retain their own licences. See [LICENSE](LICENSE), [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md), [LGPL-3](LGPL-3), [LGPL-2.1](LGPL-2.1), [GPL-2.0](GPL-2.0), [GPL-3](GPL-3) and [DENO-LICENSE.txt](DENO-LICENSE.txt). **The current build script bundles a GPL shared FFmpeg build; do not redistribute new portable/installer binaries until the exact corresponding source and build inputs for that binary have been assembled and verified.**

## Components

The committed requirements pin the Python application dependencies, including PySide6-Essentials 6.12.1, yt-dlp 2026.12.12, yt-dlp-ejs 0.9.0, Beautiful Soup 4.15.0 and Pillow 13.0.0. The packaged runtime manifest records the bundled files and hashes. The release audit documents CPython 3.13.17, Deno 2.9.9 and the FFmpeg/FFprobe build.

Qt and Shiboken are dynamically linked and subject to their applicable LGPL terms. See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for component versions, source references and redistribution gates.

## Project documentation

- [START-HERE.md](START-HERE.md) — development setup and daily workflow.
- [CHANGELOG.md](CHANGELOG.md) — chronological feature and maintenance history.
- [docs/PROJECT-TIMELINE.md](docs/PROJECT-TIMELINE.md) — stages reconstructed from repository records.
- [docs/CURRENT-STATUS.md](docs/CURRENT-STATUS.md) — verified, unverified and pending functionality.
- [docs/previous-stages/](docs/previous-stages/) — preserved historical stage reports and test logs.


## Maintainer documentation

- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Licensing status and third-party notices](LICENSING-STATUS.md)
