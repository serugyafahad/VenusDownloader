"""Fetch trusted build inputs only when their pinned SHA-256 values match."""

import hashlib, tarfile, zipfile, urllib.request
from pathlib import Path

out = Path("portable/runtime/bin")
out.mkdir(parents=True, exist_ok=True)


def acquire(name, url, sha):
    p = Path(name)
    if not p.exists():
        urllib.request.urlretrieve(url, p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != sha:
        raise ValueError(
            "Unexpected archive revision. Supply the exact pinned archive for " + name
        )
    return p


# An archive of this build can supply the exact pinned media binaries after upstream rotates snapshots.
cached = Path("Venus-Portable.zip")
if cached.exists():
    if (
        hashlib.sha256(cached.read_bytes()).hexdigest()
        != "b680185732276a8f4661bc7dd1cd777a08a9adbf68b92e72bc1b87dd3af10b22"
    ):
        raise ValueError(
            "Use the matching portable archive or remove it before a fresh build."
        )
    with zipfile.ZipFile(cached) as z:
        for k in z.namelist():
            if k.startswith("Venus/runtime/bin/") and k.endswith((".exe", ".dll")):
                (out / Path(k).name).write_bytes(z.read(k))
    raise SystemExit(0)
with tarfile.open(
    acquire(
        "deno.tgz",
        "https://registry.npmjs.org/@deno/win32-x64/-/win32-x64-2.9.9.tgz",
        "d1a9d1a73fb56c89e2bcd41b7de547a097452bc8a03f25969d1d76c74222010e",
    )
) as z:
    (out / "deno.exe").write_bytes(z.extractfile("package/deno.exe").read())
with zipfile.ZipFile(
    acquire(
        "shared.zip",
        "https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-12-13-12-49/ffmpeg-N-129944-ge061d2c014-win64-gpl-shared.zip",
        "8e44918e5253ea7ac87f80be4eb2f1ec3e95e7514bff6174670ebbf5f3022f98",
    )
) as z:
    for k in z.namelist():
        if "/bin/" in k and (
            k.endswith(".dll") or Path(k).name in ("ffmpeg.exe", "ffprobe.exe")
        ):
            (out / Path(k).name).write_bytes(z.read(k))
