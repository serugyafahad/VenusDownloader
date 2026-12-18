# Venus project timeline and evidence map

## Version and history note

The current source labels the application **Venus 0.3.0** in ui.py, diagnostics.py and the Windows installer metadata. The repository's main branch currently contains a single consolidated import commit (0ca2cc5). It does not contain one Git commit per development stage.

The sequence below is therefore reconstructed from the reports and test logs preserved in docs/previous-stages/ and the current source. It is an evidence-based project timeline, not a claim about unrecorded commit dates. The historical Stage 1 / Stage 2 / Stage 3 labels are development phases, not version numbers.

## Phase 1 — Foundation: Venus 0.3 / 0.3.0

**Delivered in source:** Windows-first PySide6 desktop app, Venus branding and welcome screen, URL analysis, format selection, queue and history, local media tools, SQLite persistence, diagnostics, URL/network guard, themes and Windows packaging source.

**Evidence:** [previous-stages/REPORT.md](previous-stages/REPORT.md).

**Acceptance limits:** the audit records package and payload integrity checks but says native Windows installation, launch, uninstall and packaged online transfer were not verified. Live delivery from third-party services is network-dependent.

## Phase 2 — Maintenance and continuation patch

**Changes recorded:** direct media routing no longer unnecessarily imports yt-dlp; resumed Content-Range boundaries and lengths are validated; active jobs are recovered; stale stop/finish flags are cleared; staging symlinks are rejected; redirect handling is hardened; errors are redacted.

**Evidence:** [previous-stages/UPGRADE-REPORT.md](previous-stages/UPGRADE-REPORT.md) and [UPGRADE-TESTS.txt](previous-stages/UPGRADE-TESTS.txt).

**Test record:** 30 passed, 3 GUI errors due to missing PySide6 in the Linux environment. No live third-party site, Windows installer or Android package was verified in that report.

## Phase 3 — Stage 1: download recovery

**Changes recorded:** segment-level checkpoints, completed-track reuse, direct HTTP resume with validators, refusal of unsafe full restarts, preservation of unverified legacy partials and one re-analysis attempt after an HTTP 403 when no data has arrived.

**Evidence:** [previous-stages/RECOVERY-STAGE.md](previous-stages/RECOVERY-STAGE.md) and [RECOVERY-TESTS.txt](previous-stages/RECOVERY-TESTS.txt).

**Test record:** 33 of 36 tests passed; three GUI tests could not run because PySide6 was unavailable. Changed media representations are conservatively stopped. Live resume and automatic adoption of old partial files are not supported.

## Phase 4 — Stage 2: compatibility and shutdown

**Changes recorded:** case-insensitive header handling, public POST redirect normalization, one-refresh refusal handling, closed-manager protection and termination of child processing processes.

**Evidence:** [STAGE2-TESTS.txt](previous-stages/STAGE2-TESTS.txt) and the current regression tests test_stage2.py, test_recovery_stage.py and test_upgrade.py.

**Test record:** 41 tests ran; 38 passed and 3 GUI tests errored because PySide6 was not installed in the Linux test environment.

## Phase 5 — Stage 3: transfer-list UI and development workspace

**Changes recorded:** scrollable download/history list, search, status filtering, progress colors, VS Code task configuration, runtime manifest and PowerShell development setup/run/test scripts.

**Evidence:** [START-HERE.md](../START-HERE.md), [Consolidated-test-results.txt](Consolidated-test-results.txt), and the current source files.

**Acceptance limits:** Windows setup, launch, final GUI rendering and release packaging still require native Windows confirmation. The installed and development instances share the same profile and must not run simultaneously.

## Current repository snapshot

The root application and installer still identify as 0.3.0. The current Home discovery implementation requests up to 12 YouTube search results per refresh, exposes five fixed topics, and schedules refresh at five-minute intervals. It does not append pages or implement infinite scrolling. The later requested feed and multi-site discovery upgrades are not represented as completed work in this branch.

The current consolidated test log records 41 tests, 38 passing and 3 GUI errors due to missing PySide6. The exact output is in [Consolidated-test-results.txt](Consolidated-test-results.txt).

For a feature-by-feature matrix, see [CURRENT-STATUS.md](CURRENT-STATUS.md). For the concise sequence, see [CHANGELOG.md](../CHANGELOG.md).
