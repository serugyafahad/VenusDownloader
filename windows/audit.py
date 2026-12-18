"""Fail closed when an executable, Qt plugin or archive member was damaged."""

import hashlib, json, struct, sys, zipfile
from pathlib import Path


def sha(f):
    with f.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


def audit(root):
    for rel in [
        "app.py",
        "Venus.exe",
        "assets/venus.png",
        "runtime/pythonw.exe",
        "runtime/python.exe",
        "runtime/python313.dll",
        "runtime/python313.zip",
        "runtime/PySide6/plugins/platforms/qwindows.dll",
        "runtime/PySide6/Qt6Widgets.dll",
        "runtime/yt_dlp/__init__.py",
        "runtime/yt_dlp_ejs/__init__.py",
        "runtime/bin/ffmpeg.exe",
        "runtime/bin/ffprobe.exe",
        "runtime/bin/deno.exe",
    ]:
        if not (root / rel).is_file():
            raise ValueError("Missing " + rel)
    files = {}
    count = 0
    for f in root.rglob("*"):
        if (
            not f.is_file()
            or "__pycache__" in f.parts
            or f.name in ("manifest.json", "Uninstall.exe")
        ):
            continue
        rel = f.relative_to(root).as_posix()
        if f.suffix.lower() in (".exe", ".dll", ".pyd"):
            with f.open("rb") as stream:
                if stream.read(2) != b"MZ":
                    raise ValueError("Invalid binary " + rel)
                stream.seek(60)
                off = int.from_bytes(stream.read(4), "little")
                stream.seek(off)
                if stream.read(6) != b"PE\0\0\x64\x86":
                    raise ValueError("Invalid x64 file " + rel)
            count += 1
        if f.suffix == ".zip":
            with zipfile.ZipFile(f) as z:
                if z.testzip():
                    raise ValueError("Bad archive " + rel)
        files[rel] = sha(f)
    print(count, "Windows PE headers;", len(files), "files")
    return files


if __name__ == "__main__":
    root = Path(sys.argv[1])
    manifest = root / "manifest.json"
    hashes = audit(root)
    if "--create" in sys.argv:
        manifest.write_text(
            json.dumps(hashes, sort_keys=True, indent=1), encoding="utf8"
        )
    elif hashes != json.loads(manifest.read_text()):
        raise ValueError("Manifest mismatch")
