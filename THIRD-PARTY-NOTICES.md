# Third-party notices and redistribution inventory

The MIT licence in [LICENSE](LICENSE) applies only to original Venus source code and project documentation owned by the project author. It does not relicense third-party libraries, runtime binaries, media codecs, fonts, icons, or other bundled material.

This inventory reflects the current source and build scripts. Re-check the exact files and versions in every portable and installer release.

## PySide6 / Qt for Python

The Windows runtime manifest includes PySide6/Qt DLLs and Python bindings. Qt for Python is offered under LGPLv3, GPLv3, or a commercial licence. Venus intends to use the LGPLv3 option for the PySide6 components.

- Upstream: https://doc.qt.io/qtforpython-6/
- Licence information: https://doc.qt.io/qtforpython-6/licenses.html
- LGPLv3 text: [LGPL-3](LGPL-3)
- Corresponding source: https://code.qt.io/cgit/pyside/pyside-setup.git/

The distributed application must retain the LGPL notice and text, provide the applicable corresponding source for Qt/PySide6 libraries and modifications, and preserve users' ability to replace/relink those libraries. The portable runtime keeps Qt DLLs as separate files; verify the actual installer and installed layout preserve those rights.

## FFmpeg / FFprobe — GPL shared build

The current `windows/media_runtime.py` pins and downloads the immutable archive `ffmpeg-N-129944-ge061d2c014-win64-gpl-shared.zip` from BtbN/FFmpeg-Builds release `autobuild-2026-12-13-12-49` (rather than the moving `latest` alias). The pinned SHA-256 is:

`8e44918e5253ea7ac87f80be4eb2f1ec3e95e7514bff6174670ebbf5f3022f98`

The matching upstream release was the 2026-12-13 auto-build, FFmpeg revision `N-129944-ge061d2c014`. This is explicitly a **GPL shared** build, not an LGPL-only build.

- Build project: https://github.com/BtbN/FFmpeg-Builds
- Matching release: https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-12-13-12-49
- FFmpeg source revision: https://github.com/FFmpeg/FFmpeg/tree/ge061d2c014
- FFmpeg legal/licensing guidance: https://ffmpeg.org/legal.html
- GPLv2 text: [GPL-2.0](GPL-2.0)
- LGPLv2.1 text: [LGPL-2.1](LGPL-2.1). Preserve all upstream notices for the exact shared build and its linked libraries.

The archive is marked GPL because it includes GPL-licensed components. The exact enabled external libraries, build configuration, corresponding source package and all notices must be verified against the pinned binary before redistribution. The upstream FFmpeg source revision alone may not be sufficient if the build includes external libraries or patches. The project currently does not include a verified complete corresponding-source bundle for this exact binary. **Do not publish or redistribute a new Venus binary containing this FFmpeg build until that source-and-notice package has been assembled and checked.**

## Deno

The portable runtime includes Deno. Its MIT licence text is included as [DENO-LICENSE.txt](DENO-LICENSE.txt).

- Upstream: https://github.com/denoland/deno
- Licence: MIT

## Python and Python packages

The portable runtime includes CPython and Python packages. Their licences and notices are carried in the corresponding upstream distributions and/or package metadata. The build manifest hashes runtime files, but it is not a licence manifest. Preserve all package licence files shipped in the runtime and generate a versioned software bill of materials for each release.

Notable dependencies include yt-dlp, yt-dlp-ejs, Beautiful Soup, Pillow, Mutagen, Brotli, Certifi, PySide6-Essentials and their transitive dependencies. Check the exact licence metadata for the pinned package versions at build time.

## Release checklist

Before publishing a portable archive or installer:
1. Generate a complete SBOM from the exact runtime directory.
2. Retain all upstream licence and copyright files from each package.
3. Verify Qt/PySide6 LGPL replacement/relinking requirements for the actual installer and portable layout.
4. Assemble and provide the complete corresponding source and build configuration for the exact GPL FFmpeg binary and all GPL components.
5. Include the licence texts and this notice in the installed application and downloadable archive.
6. Record exact hashes, source revisions and build configuration in the release record.

This inventory is not a complete SBOM or legal opinion.