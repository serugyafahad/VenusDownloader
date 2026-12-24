import json, ssl, platform, os, sys, tempfile, shutil, subprocess, hashlib, re, zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
TOOLS = BASE / "runtime" / "bin"


def redact(t):
    t = re.sub(r"(?i)(https?://|www\.)\S+", "[link]", str(t))
    t = re.sub(
        r"(?i)(token|signature|password|authorization|cookie|bearer|key)(?:\s*[:=]\s*|\s+)[^\n]+",
        r"\1 [hidden]",
        t,
    )
    return t.replace(str(Path.home()), "~")[:3000]


def tool(name):
    if (BASE / "runtime").exists():
        p = TOOLS / (name + ".exe")
        return str(p) if p.is_file() else None
    return shutil.which(name)


def execute(argv):
    p = subprocess.run(
        argv,
        timeout=20,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if p.returncode:
        raise ValueError(redact(p.stderr.decode(errors="replace")[-500:]))
    return p.stdout.decode(errors="replace")


def report(cfg, root, network, analysis, download):
    from PySide6.QtCore import qVersion

    from updater import CURRENT_VERSION

    lines = [
        f"VENUS   /   {CURRENT_VERSION}",
        "Windows x64 folder distribution"
        if (BASE / "runtime").exists()
        else "Development mode",
        platform.platform(),
        str(BASE),
        f"Qt {qVersion()}  ·  Python {platform.python_version()}",
        network,
    ]
    try:
        from yt_dlp.version import __version__
        import yt_dlp_ejs

        lines.append("yt-dlp " + __version__ + "  ·  EJS " + yt_dlp_ejs.version)
    except ImportError as e:
        lines.append(str(e))
    for n in ("ffmpeg", "ffprobe", "deno"):
        try:
            lines.append(
                execute(
                    [tool(n), "--version" if n == "deno" else "-version"]
                ).splitlines()[0][:100]
            )
        except Exception as e:
            lines.append(n + " unavailable. Verify dependencies. " + str(e))
    try:
        lines.append(
            ssl.OPENSSL_VERSION
            + " · "
            + str(len(ssl.create_default_context().get_ca_certs()))
            + " trusted CA certificates loaded"
        )
    except Exception as e:
        lines.append("TLS error " + str(e))
    try:
        dest = Path(cfg["folder"])
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest):
            pass
        lines.append(
            "Destination writable • %.1f GiB free"
            % (shutil.disk_usage(dest).free / 1024**3)
        )
    except Exception as e:
        lines.append("Destination error " + str(e))
    for name, msg in [
        ("Last analysis error", analysis),
        ("Last transfer error", download),
    ]:
        lines.append(name + " • " + (msg or "None recorded"))
    for f in ("launcher.log", "recovery.log"):
        p = root / f
        lines.append(
            f
            + " • "
            + (
                p.read_text(
                    encoding="utf-16-le" if f == "launcher.log" else "utf8",
                    errors="replace",
                )[-400:]
                if p.exists()
                else "No recorded errors"
            )
        )
    return redact("\n".join(lines))


def media_test():
    from processing import probe

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "Sample Ω.wav"
        execute(
            [
                tool("ffmpeg"),
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=duration=0.25",
                str(p),
            ]
        )
        probe(p, "audio")
    return "FFmpeg created a tone and FFprobe confirmed the audio stream."


def extraction_test():
    from adapters import engine, normalize
    from yt_dlp.extractor.youtube import YoutubeIE

    with engine({}) as y:
        if (
            not YoutubeIE.suitable(normalize("https://youtube.com/live/mxa-UtfD0zE"))
            or not y._request_director.handlers
        ):
            raise ValueError("Extractor routing failed.")
    return "Extractor and YouTube routing loaded. This offline check does not contact the site."


def update_check():
    from guard import fetch, check
    from yt_dlp.version import __version__

    with fetch("https://pypi.org/pypi/yt-dlp/json", {}) as r:
        check(r)
        latest = json.loads(r.read(8000000))["info"]["version"]
    return f"Installed yt-dlp {__version__}   ·   PyPI stable {latest}. Updates require a tested Venus build."


def verify(archive=None):
    m = BASE / "manifest.json"
    if not m.exists():
        return "No package manifest in development mode."
    manifest = json.loads(m.read_text())

    def ok(p, h):
        if not p.is_file():
            return False
        with p.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == h

    bad = [k for k, h in manifest.items() if not ok(BASE / k, h)]
    if archive and bad:
        restored = []
        with zipfile.ZipFile(archive) as z:
            for k in bad:
                if (
                    not k.startswith("runtime/")
                    or ".." in k
                    or (BASE / k).resolve().is_relative_to(BASE.resolve()) is False
                ):
                    continue
                target = BASE / k
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    dir=target.parent, delete=False
                ) as tmp:
                    temp = Path(tmp.name)
                try:
                    with z.open("Venus/" + k) as src, temp.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    if not ok(temp, manifest[k]):
                        raise ValueError("Wrong package version. File rejected.")
                    if target.exists():
                        shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
                    temp.replace(target)
                    restored.append(k)
                finally:
                    temp.unlink(missing_ok=True)
        return f"Restored {len(restored)} of {len(bad)} files. Restart Venus. Reinstall for locked or application files."
    return (
        ("Damaged or missing files\n" + "\n".join(bad[:20]))
        if bad
        else f"All {len(manifest)} packaged files match their SHA-256 hashes."
    )
