# Security Policy

## Supported versions
The current development snapshot is the primary target for security fixes. The README identifies this repository as a preview, not a verified production release.

## Reporting
Use GitHub's **Report a vulnerability** feature for private reports when available. Do not publish signed URLs, cookies, authorization headers, private media links, local database files, downloaded content or unredacted diagnostics in public issues.

If private reporting is unavailable, open a minimal issue requesting a private contact route. Include the affected commit, Windows/Python versions, impact and sanitized reproduction steps.

## Security-sensitive areas
Reports involving URL parsing, redirects, public-address validation, archive/path handling, subprocesses, SQLite data, updater/installer integrity, HTTP range validation, temporary files or credential leakage are in scope.

Test only with media and systems you are authorized to access. Do not attempt to bypass DRM, paywalls, private sessions or provider access controls. Please allow maintainers reasonable time to investigate before public disclosure.