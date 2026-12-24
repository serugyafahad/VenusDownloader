# Venus 0.3.0 — current implementation and acceptance status

This report describes the 0.3.0 baseline and the current repair branch separately. Features on the repair branch are not treated as merged or release-verified until CI and Windows acceptance pass.

## Version truth

The current source labels the application **0.3.0** in the UI, diagnostics output and NSIS installer metadata. The main branch has the consolidated source publication and documentation-alignment commits. Earlier phases are documented in historical reports; they are not separate release commits.

## Feature status

| Area | Present in current source | Verification / remaining work |
|---|---|---|
| Desktop shell and branding | PySide6 app, Venus assets, welcome screen, single-instance lock, Arial base font | Offscreen GUI tests were blocked in the recorded Linux run because PySide6 was unavailable. Native Windows acceptance pending. |
| Home YouTube discovery | Five topic chips; YouTube search via yt-dlp; thumbnail retrieval; per-card download and context actions | Repair branch adds scroll-triggered 12-result pages and duplicate suppression. Provider-side pagination limits still apply; no unlimited continuation-token guarantee. |
| Feed refresh | Refresh action and five-minute due timer while Home is active and online | Repair branch appends pages and preserves existing cards on errors. No one-minute default, RSS/API discovery source or freshness guarantee. |
| Search | Search field reruns a YouTube query from Home | No distinct Search Results page, no paginated result stream, no advanced filters or guaranteed upload-date sort. |
| Download URL analysis | Repair branch tries the installed yt-dlp extractor registry before static-page fallback, restores yt-dlp's default JavaScript runtime behavior when no bundled Deno path is found, and retains extractor warning/error details | Metadata does not prove the media server will deliver a file. Site-by-site live verification remains pending. |
| Website routes | Routing includes YouTube, Facebook, Instagram, TikTok, X/Twitter, Reddit, Vimeo, Dailymotion, Pinterest, SoundCloud, Telegram public links, Internet Archive, Google Drive and Dropbox | These are implemented route targets, not a verified compatibility certification. HTTP 403, rate limits, expired URLs and provider changes remain possible. |
| Transfer queue | Persistent queue states, progress, pause/cancel controls and local history | Direct HTTP resume requires valid byte ranges and a matching validator. Extracted tracks may restart on retry. Some processing cancellation is delayed until a safe boundary. |
| Recovery | Range validation, checkpoints / completed-track reuse and refusal of unsafe full restarts are recorded in the recovery-stage implementation | Changed stream representations are stopped conservatively. Live resume and automatic adoption of legacy partials are not supported. Test real interruptions on Windows. |
| Media processing | FFmpeg / FFprobe conversion, merging, frame extraction and checksum tools | Not every codec combination, cover/subtitle path or cancellation edge has been certified. |
| Local data | SQLite settings, history, queue persistence and migration logic | User-specific migration and long-term profile behavior require Windows acceptance. Back up the profile before manual repair. |
| Security and privacy | Public-address validation, redirect checks, TLS verification, filename handling, starter domain/content rules, no app accounts or analytics | Filtering is not comprehensive and is not a malware detector. Do not treat it as a guarantee against explicit or unsafe content. |
| Application updates | In-app Update button checks the official stable GitHub release and opens the official release / Windows installer page | Manual installation; no silent replacement or automatic rollback. |
| Windows packaging | Launcher source, runtime manifest, portable builder, NSIS installer source and verification scripts | Native Windows install / run / upgrade / uninstall tests have not been recorded as passed. No signed production release is claimed. |
| Android / web | Some Android branding assets only | No completed Android app/APK, hosted web app or server backend in this repository. |

## Home feed behavior as implemented

The repair-branch ui.py implementation:

- Requests YouTube search results in 12-item pages.
- Loads another page when the user scrolls near the end of the current Home feed.
- Appends cards in place and suppresses duplicate video IDs.
- Resets the feed when the category or query changes; a failed page load retains cards already displayed.
- Uses the five fixed topics For you, Music, Sports, Education and Technology.
- Refreshes the active Home feed every 300 seconds.
- Caps a query at 1,000 requested results; provider ranking and result caps still apply.
- Loads preview thumbnails asynchronously and checks a generation value before applying late thumbnail results.

Therefore, the following user-requested items are **pending**, not complete:

- Provider-native continuation-token pagination and an unlimited Home feed. The repair branch uses bounded yt-dlp search pages and is still subject to provider result caps.
- Infinite search results and a separate search page.
- True Recently uploaded sorting using publication timestamps.
- More categories and genuine category-specific provider filters.
- Faster configurable refresh with quota-aware backoff.
- Multi-source discovery (for example, supported RSS or YouTube Data API integration).
- Search cancellation that restores a separately preserved Home state.
- Distinguishing newly retrieved content from cached results with a trustworthy last-updated timestamp.

## Website compatibility status

The adapter now attempts the full installed yt-dlp extractor registry for public media pages, rather than treating the curated SITES list as the complete set. It then falls back to direct URLs and static-page links. The release audit does not certify end-to-end delivery for every extractor. The audit records:

- Direct media files tested against local HTTP fixtures.
- HLS / DASH and paired-track merging tested with controlled local fixtures.
- YouTube replay metadata successfully extracted in the audit environment, but a sample media request received HTTP 403 from that environment's gateway.
- The repair branch removes an explicit empty JavaScript-runtime override, allows yt-dlp's EJS GitHub fallback component, and surfaces extractor warnings/errors instead of discarding them. Live YouTube verification is still required.
- Facebook, Instagram, TikTok, X/Twitter, Reddit, Vimeo, Dailymotion, SoundCloud, Pinterest and other listed routes were not certified by successful live download tests.
- Authentication-required, private, DRM-protected, paywalled and encrypted sources are unsupported.

A website should only be called fully supported after current metadata, video/audio delivery and recovery behavior have each been tested with permitted public content.

## Test evidence

The committed [consolidated test output](Consolidated-test-results.txt) reports:

- **41 tests run**
- **38 passed**
- **3 errored**: test_ui, test_widgets, test_gui_launch
- All three errors trace to ModuleNotFoundError: No module named 'PySide6' in the Linux test environment.

The tests that passed cover local transfer fixtures, range handling, stream processing, URL guard behavior, recovery logic, storage migration, diagnostics and media operations. This test record is not a current Windows test run and is not an all-green suite.

Earlier stage-specific test records are retained under [previous-stages](previous-stages/).

## Required acceptance gates

1. **Repair-branch CI:** confirm the new Python compile and site-compatibility regression workflow passes.
2. **Windows baseline:** run setup, launch, shutdown and the full test suite on the target Windows x64 environment.
3. **Feed correctness:** implement and test pagination, deduplication, actual upload-date ordering, cache provenance and search/Home navigation restoration.
4. **Site verification:** run permitted end-to-end video and audio downloads per provider; record metadata, transfer, merge and resume outcomes separately.
5. **Recovery:** test interruption at different file sizes, changed signed URLs, validator mismatch, range refusal, completed-track reuse and crash recovery.
6. **Packaging:** run a clean Windows build, install, launch, upgrade and uninstall; verify that user data is preserved and hashes match.
7. **Security:** audit network redirects, private-address blocking, logs and persistent signed URLs; keep the limitations of content filtering explicit.
8. **Performance:** measure UI responsiveness, memory use and thumbnail loading during long browsing and queue sessions on the target 8 GB machine.
9. **Other platforms:** only begin Android / web implementation after the Windows acceptance gates are satisfied.

## Historical documentation policy

Files under docs/previous-stages/ are retained as historical evidence. Do not rewrite their original test outputs or patch notes to make them appear to describe the current branch. Use this report for current status and the [project timeline](PROJECT-TIMELINE.md) for chronology.
