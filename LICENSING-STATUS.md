# Licensing status

**Original-source licence: MIT.**

## Original Venus code

Original Venus source code and project documentation in this repository are licensed under the MIT License. See [LICENSE](LICENSE). The MIT licence does not relicense third-party libraries or bundled runtime binaries.

## Third-party runtime

The portable build includes PySide6/Qt libraries, Deno, Python packages, FFmpeg and FFprobe. Their licences remain separate and are recorded in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). The LGPLv3, LGPLv2.1 and GPLv2 licence texts are included as [LGPL-3](LGPL-3), [LGPL-2.1](LGPL-2.1) and [GPL-2.0](GPL-2.0); the existing [GPL-3](GPL-3) and [DENO-LICENSE.txt](DENO-LICENSE.txt) files are retained.

## Important FFmpeg distribution gate

The build script downloads a **GPL shared** FFmpeg archive, not an LGPL-only build. Its pinned SHA-256 and matching upstream build/revision are recorded in THIRD-PARTY-NOTICES.md.

The repository does not yet contain a verified complete corresponding-source bundle for that exact FFmpeg binary and all enabled external libraries/build inputs. The upstream FFmpeg source revision and BtbN build repository are identified, but that is not the same as independently verifying the full corresponding-source package. **Do not publish or redistribute new Venus portable/installer binaries containing this FFmpeg build until the exact source, build configuration, dependency sources and required notices have been assembled and checked.**

The portable build script now fails closed unless the required FFmpeg source archive, BtbN build-source archive, build configuration, GPL/LGPL texts and dependency-source directory are present under `third_party_sources/ffmpeg/`. When supplied, that source package is copied into the portable distribution.

## Qt/PySide6

The packaged runtime uses the LGPLv3 option for PySide6/Qt, subject to its requirements. Retain the LGPL notice and text, provide corresponding source for Qt/PySide6 and modifications, and preserve user replacement/relinking rights in the installed and portable layouts.

## Release gate

The original Venus source licence and GitHub metadata discrepancy are resolved by the root MIT licence. The third-party inventory is explicit. **The FFmpeg corresponding-source package and actual Qt relinking/installer compliance remain release blockers**, and the build script prevents creation of a redistributable package until the FFmpeg source package is supplied. This is a project record, not legal advice.
