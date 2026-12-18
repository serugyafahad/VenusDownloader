import threading, json, tempfile
from diagnostics import tool, execute

slot = threading.Semaphore(1)
import subprocess, shutil, hashlib, os
from pathlib import Path

VIDEO = "mp4 webm mkv mov avi".split()
AUDIO = "mp3 wav aac m4a flac ogg opus".split()
FORMATS = VIDEO + AUDIO + ["srt", "vtt", "ass"]


def digest(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(cmd, stop=None):
    if stop is not None:
        from streams import Stop
        if stop.is_set():
            raise Stop()
        with tempfile.TemporaryFile() as log:
            with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
                import time
                deadline = time.monotonic() + 14400
                try:
                    while proc.poll() is None:
                        if stop.wait(0.2):
                            raise Stop()
                        if time.monotonic() >= deadline:
                            raise ValueError("Media processing timed out.")
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        try:
                            proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                if stop.is_set():
                    raise Stop()
                if proc.returncode:
                    log.seek(0, 2)
                    log.seek(max(0, log.tell() - 500))
                    raise ValueError("Media processing failed. " + log.read().decode(errors="replace"))
        return
    result = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=14400,
    )
    if result.returncode:
        raise ValueError(
            "Processing failed. Check the file, tracks and output format.\n"
            + result.stderr.decode(errors="replace")[-500:]
        )


def convert(
    src,
    dst,
    second="",
    start=0,
    length=0,
    rate=192,
    crf=23,
    title="",
    merge=False,
    progress=None,
    stop=None,
):
    ff = tool("ffmpeg")
    if not ff:
        raise ValueError("Install FFmpeg and add it to PATH, then restart Venus.")
    fmt = Path(dst).suffix[1:].lower()
    if fmt not in FORMATS:
        raise ValueError("Select a supported output extension.")
    cmd = [ff, "-nostdin", "-n", "-loglevel", "error", "-threads", "2"]
    for x in (src, second):
        if x:
            p = Path(x).resolve(strict=True)
            if not p.is_file():
                raise ValueError("Select a local file.")
            cmd += [
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,matroska,webm,avi,mp3,wav,flac,ogg,aac,srt,webvtt,ass,mpeg,mpegts,flv,image2pipe",
                "-i",
                str(p),
            ]
    if start:
        cmd += ["-ss", str(start)]
    if length:
        cmd += ["-t", str(length)]
    if title:
        cmd += ["-metadata", "title=" + title]
    if second:
        if Path(second).suffix.lower() in (".vtt", ".srt", ".ass"):
            cmd += [
                "-map",
                "0:v:0",
                "-map",
                "0:a?",
                "-map",
                "1:s:0",
                "-c:s",
                {"mp4": "mov_text", "mov": "mov_text", "webm": "webvtt"}.get(
                    fmt, "srt"
                ),
            ]
        else:
            cmd += ["-map", "0:v:0", "-map", "1:a:0", "-shortest"]
    if merge:
        cmd += ["-c", "copy"]
    elif fmt in AUDIO:
        cmd += ["-vn"]
        if fmt not in ("wav", "flac"):
            cmd += ["-b:a", str(rate) + "k"]
    elif fmt in VIDEO:
        if fmt == "avi":
            cmd += ["-c:v", "mpeg4", "-q:v", str(max(2, crf // 4))]
        else:
            cmd += [
                "-c:v",
                "libvpx-vp9" if fmt == "webm" else "libx264",
                "-crf",
                str(crf),
            ]
        cmd += ["-b:a", str(rate) + "k", "-threads", "2"]
    with slot:
        if not progress:
            run(cmd + [str(Path(dst).absolute())], stop=stop)
            return
        info = probe(src)
        duration = length or max(
            0, float(info.get("format", {}).get("duration") or 0) - start
        )
        with tempfile.TemporaryFile() as log:
            with subprocess.Popen(
                cmd + ["-progress", "pipe:1", "-nostats", str(Path(dst).absolute())],
                stdout=subprocess.PIPE,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as p:
                for line in p.stdout:
                    if line.startswith(b"out_time_us=") and duration:
                        try:
                            progress(
                                min(
                                    99,
                                    max(
                                        0,
                                        int(
                                            float(line.split(b"=")[1])
                                            / 10000
                                            / duration
                                        ),
                                    ),
                                )
                            )
                        except ValueError:
                            pass
                if p.wait() != 0:
                    log.seek(0)
                    raise ValueError(
                        "Conversion failed. Check tracks and format.\\n"
                        + log.read()[-400:].decode(errors="replace")
                    )
        probe(dst)
        progress(100)


def probe(path, kind=None, paired=False):
    exe = tool("ffprobe")
    if not exe:
        raise ValueError(
            "FFprobe missing. Use Diagnostics to verify or restore the runtime."
        )
    info = json.loads(
        execute(
            [
                exe,
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,matroska,webm,avi,mp3,wav,flac,ogg,aac,srt,webvtt,ass,mpeg,mpegts,flv,image2pipe",
                "-show_entries",
                "stream=codec_type,codec_name:stream_disposition=attached_pic:format=duration",
                "-of",
                "json",
                str(Path(path).resolve()),
            ]
        )
    )
    kinds = {
        s.get("codec_type")
        for s in info.get("streams", [])
        if s.get("codec_name") and not s.get("disposition", {}).get("attached_pic")
    }
    if not kinds or (kind and kind not in kinds) or (paired and "audio" not in kinds):
        raise ValueError("Media verification failed. A required stream is missing.")
    return info


def snapshot(src, dst, start):
    probe(src, "video")
    run(
        [
            tool("ffmpeg"),
            "-nostdin",
            "-n",
            "-loglevel",
            "error",
            "-protocol_whitelist",
            "file",
            "-ss",
            str(start),
            "-i",
            str(Path(src).resolve()),
            "-frames:v",
            "1",
            str(Path(dst).resolve()),
        ]
    )
    if not Path(dst).is_file() or not Path(dst).stat().st_size:
        raise ValueError("No frame at that time. Choose an earlier start.")


def embed_cover(src, stage, j, cfg):
    from guard import fetch, check, ext
    from PIL import Image
    import io

    with fetch(j["thumb"], cfg) as response:
        check(response)
        data = response.read(3000001)
    if len(data) > 3000000:
        raise ValueError("Cover exceeds 3 MB.")
    image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
    if image.width * image.height > 8000000:
        raise ValueError("Cover image too large.")
    image.thumbnail((1024, 1024))
    jpg = stage / "art.jpg"
    image.convert("RGB").save(jpg)
    fmt = ext(j["name"])
    if fmt not in ("mp3", "m4a", "mp4"):
        raise ValueError("Unsupported artwork container.")
    output = stage / ("tagged." + fmt)
    output.unlink(missing_ok=True)
    with slot:
        run(
            [
                tool("ffmpeg"),
                "-nostdin",
                "-n",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,mp3",
                "-i",
                str(src),
                "-i",
                str(jpg),
                "-map",
                "0",
                "-map",
                "1:v:0",
                "-c",
                "copy",
                "-disposition:v:" + ("1" if fmt == "mp4" else "0"),
                "attached_pic",
                "-metadata",
                "title=" + j["title"],
                str(output),
            ]
        )
    return output
