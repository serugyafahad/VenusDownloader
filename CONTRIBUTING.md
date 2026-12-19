# Contributing to Venus

Venus is a Windows-first PySide6 media utility for public, authorized media. Contributions must preserve user privacy, access controls and the documented distinction between implemented behavior and planned work.

## Development setup
Use the repository's documented Windows workflow:
1. Read [START-HERE.md](START-HERE.md).
2. Run `Setup-Dev.ps1` to prepare the pinned development runtime.
3. Run `Run-Dev.ps1` for the development application.
4. Run `Test-Dev.ps1` for compile and unittest checks.

Do not run the installed and development copies simultaneously; they share per-user data and locks.

## Tests and pull requests
- Add regression tests for every bug fix.
- Include sanitized URLs, HTTP response characteristics and environment details where relevant; never include signed/private URLs, cookies, tokens or personal data.
- Run the full test script and report exact pass/error counts.
- For packaging changes, state whether a native Windows build and install/upgrade/uninstall cycle were tested.
- Update CHANGELOG.md and docs/CURRENT-STATUS.md for user-visible changes.

## Responsible functionality
Do not add DRM, paywall, login, private-session or provider access-control bypasses. Respect copyright, provider terms and user authorization. Do not claim a site is supported solely because an extractor route exists.

By contributing, you confirm that you have the right to submit the work under the project's applicable licence. The repository's source-licence metadata and included third-party notices must be reconciled before external contributions are accepted.