# Venus changelog

This changelog reconstructs the documented development sequence from the reports committed under docs/previous-stages/, the current source and the consolidated test log. The repository history includes the consolidated source publication and subsequent documentation alignment; development work also continues on feature branches. These entries are **project phases**, not individual Git commit dates.

## Update center and compatibility follow-up — feature branch

- Added a persistent **Update** action to the application header, with asynchronous checks against the official stable GitHub release channel.
- Added version comparison, release-note display, official installer/release-page selection and explicit user confirmation before opening a download.
- Restricted release and installer links to the exact Venus GitHub repository and rejected path traversal, draft releases and prereleases.
- Kept the installed version at 0.3.0; no new stable Venus release is published yet. The updater reports this accurately rather than claiming the application is current.
- Added updater unit tests and included the updater module in portable packaging and uninstall cleanup.
- Corrected unknown-site routing so ordinary static HTML links are checked before yt-dlp's Generic extractor; known providers still use their provider extractor first.
- Expanded CI to run application and compatibility tests with headless Qt and media dependencies. Full Windows acceptance remains separate.

## Compatibility repair branch — pending verification

- Added yt-dlp extractor-first routing for public media pages, with direct-file and static-page fallback.
- Restored yt-dlp's default JavaScript runtime selection when Venus has no explicit bundled Deno path; enabled the official EJS GitHub fallback component.
- Captured yt-dlp warnings/errors and retained actionable extraction details in failures.
- Added scroll-triggered 12-result Home feed pages, duplicate suppression and append-in-place rendering.
- Added focused compatibility regression tests and a GitHub Actions compile/test workflow. CI and Windows end-to-end results must pass before merging or calling the repair complete.

## Current repository snapshot — Venus 0.3.0

- Consolidated Windows-first PySide6 application source, assets, runtime manifest, diagnostics, tests, PowerShell scripts and VS Code tasks.
- YouTube Home discovery panel with five topic chips and a fixed 12-result search request.
- Automatic Home refresh scheduled every five minutes while Home is active and the network is available.
- Persistent download queue, local media tools, SQLite profile data, security checks and Windows packaging sources.
- Consolidated test record: 41 tests, 38 passed and 3 GUI errors caused by missing PySide6 in the Linux test environment.
- Windows-native acceptance and live third-party site delivery remain open.

## Documented development phases

### Foundation — Venus 0.3 / 0.3.0

The original desktop application established the Venus branding, welcome flow, URL analysis, format selection, transfer queue, media conversion, local history, settings, diagnostics, privacy controls and Windows packaging.

The 0.3.0 release audit records the runtime integrity checks, launcher, installer and portable package work. It explicitly leaves native Windows installation and execution unverified.

### Maintenance and continuation patch

The source-only maintenance patch retained the original architecture and branding while correcting direct-URL routing, resumed Content-Range validation, stale stop/finish flags, staging symlink checks, redirect handling and error redaction.

Its report records 30 passing tests and 3 GUI errors caused by unavailable PySide6 in the Linux environment. It was not a new Windows release.

### Stage 1 — download recovery

The recovery stage added or strengthened segment-level checkpoints, reuse of completed tracks, direct HTTP resume with validators, refusal of unsafe full restarts, preservation of unverified legacy partial files and a single fresh analysis after an HTTP 403 when no bytes had been received.

The stage report records 33 of 36 tests passing, with three GUI tests blocked by missing PySide6. It also states that changed media representations are stopped conservatively, live resume is unsupported and legacy partial files are not automatically adopted.

### Stage 2 — compatibility and shutdown

The next compatibility work addressed case-insensitive headers, public POST redirect normalization, single-refresh behavior after access refusal, manager shutdown behavior and termination of child processing processes.

The consolidated Stage 2 log records 41 tests, 38 passing and 3 GUI errors from missing PySide6. This is a Linux test-environment limitation, not a successful Windows GUI verification.

### Stage 3 — transfer-list UI and development workspace

The consolidated development workspace retained the original source and runtime assets while adding the scrollable transfer list, search, status filters, progress-state colors, VS Code tasks, development setup/run/test scripts and a runtime integrity manifest.

The Stage 3 handoff warns that the installed and development copies share the same per-user database and must not run simultaneously. It also records that the release build pipeline and Windows rendering still needed user confirmation.

## What is not a completed phase

The later requested improvements to unlimited Home discovery, infinite search pagination, true Recently uploaded ordering, shorter refresh intervals, separate search navigation, broad feed providers and verified multi-site downloads are **not present as completed features in this source snapshot**. They are listed as follow-up work in [CURRENT-STATUS.md](docs/CURRENT-STATUS.md).

## Historical evidence

- [0.3.0 release audit](docs/previous-stages/REPORT.md)
- [Maintenance / continuation report](docs/previous-stages/UPGRADE-REPORT.md)
- [Stage 1 recovery report](docs/previous-stages/RECOVERY-STAGE.md)
- [Stage 1 recovery tests](docs/previous-stages/RECOVERY-TESTS.txt)
- [Stage 2 test log](docs/previous-stages/STAGE2-TESTS.txt)
- [Stage 3 consolidated test results](docs/Consolidated-test-results.txt)
