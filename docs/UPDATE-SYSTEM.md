# Venus application update workflow

## Purpose

Venus provides a visible, user-initiated **Update** action in the application header.
The action checks the official stable GitHub release channel and reports whether a
newer application version is available.

## User experience

1. The user selects **Update** from the application header.
2. Venus checks release metadata asynchronously so the interface remains responsive.
3. Venus distinguishes an available update, an already-current installation, no
   published stable release, and a network or metadata error.
4. When an update is available, Venus shows the release notes and offers to open the
   official Windows installer asset. If that asset is absent, it opens the official
   release page instead.
5. The user downloads and runs the installer manually. Venus must be closed before
   the installer is run.

## Trust and safety

- Release metadata is retrieved through the existing network guard.
- Release and installer URLs are accepted only when they belong to the exact
  `serugyafahad/VenusDownloader` GitHub release paths.
- Draft and prerelease builds are not offered as stable updates.
- A missing release is not misreported as an up-to-date installation.
- No update is downloaded or installed without an explicit user action.
- This first iteration does not implement silent replacement, automatic restart,
  installer signature verification, staged rollback, or portable-folder replacement.

## Packaging requirements

The build must include `updater.py` in the portable package. The installer updates
application files in its installation directory; user settings and history remain in
the separate per-user Venus data directory. Native Windows upgrade acceptance is
still required before calling this workflow production-ready.

## Version policy

The application version remains `0.3.0` until a tested release is deliberately
published. The updater must not invent a version or treat a branch commit as a
published application release.
