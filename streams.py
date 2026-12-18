"""Download only public HTTP resources. No network playlists reach FFmpeg."""

import re, time, shutil, os, json, hashlib
from urllib.parse import urljoin, urlsplit
from guard import fetch, check, validate, matches
from processing import convert


class Stop(Exception):
    pass


def hls(t, cfg, job, stop):
    last = None
    init = None
    while True:
        if stop.is_set():
            raise Stop()
        with fetch(t["url"], cfg, t["headers"]) as r:
            check(r)
            data = r.read(8000001)
            base = r.url
        if len(data) > 8000000:
            raise ValueError("Playlist too large.")
        text = data.decode("utf-8-sig").strip()
        if not text.startswith("#EXTM3U"):
            raise ValueError("Invalid HLS response.")
        if re.search(r"#EXT-X-(?:SESSION-)?KEY:(?!METHOD=NONE)", text):
            raise ValueError("Encrypted playlists are unsupported.")
        if "#EXT-X-BYTERANGE" in text or "#EXT-X-STREAM-INF" in text:
            raise ValueError("Choose a single, non-byte-range HLS variant.")
        seq = int((re.findall(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", text) or ["0"])[0])
        for line in map(str.strip, text.splitlines()):
            if line.startswith("#EXT-X-MAP:"):
                match = re.search(r'URI="([^"]+)"', line)
                if not match or "BYTERANGE" in line:
                    raise ValueError("Unsupported initialization segment.")
                if init != match[1]:
                    init = match[1]
                    yield urljoin(base, init), None
            if not line or line.startswith("#"):
                continue
            if last is None or seq > last:
                if last is not None and seq > last + 1:
                    raise ValueError("Live stream skipped segments. Restart recording.")
                yield urljoin(base, line), None
                last = seq
                if job.get("finish"):
                    return
            seq += 1
        if "#EXT-X-ENDLIST" in text or job.get("finish"):
            return
        if not job.get("live"):
            raise ValueError("The playlist is still live. Reanalyze after it ends.")
        if stop.wait(2):
            raise Stop()


def chunks(t, cfg, j, stop):
    if t["protocol"].startswith("m3u8"):
        yield from hls(t, cfg, j, stop)
        return
    if t.get("fragments"):
        for fragment in t["fragments"]:
            loc = fragment.get("url") or fragment.get("path")
            if not loc:
                raise ValueError("Missing media segment.")
            yield urljoin(t.get("base") or t["url"], loc), None
        return
    if t.get("n") and matches(urlsplit(t["url"]).hostname, ["googlevideo.com"]):
        for start in range(0, t["n"], 8 * 1024**2):
            yield t["url"], (start, min(t["n"], start + 8 * 1024**2) - 1)
    else:
        yield t["url"], None


def receive(t, path, cfg, j, report, stop, prior):
    cap = cfg["limit"] * 1024**3
    speed = cfg.get("speed", 0) * 1024
    if t.get("n") and t["n"] > cap:
        raise ValueError(
            "Raise the size limit under Settings or choose a lower quality."
        )
    started = time.monotonic()
    marker = path.with_suffix('.checkpoint.json')
    identity = hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()
    if path.with_suffix(".unverified.part").exists():
        raise ValueError("Unverified partial stream preserved; automatic restart disabled.")
    saved = json.loads(marker.read_text()) if marker.exists() else None
    if saved and saved['identity'] != identity:
        raise ValueError('Media representation changed; partial data preserved. Restart explicitly if needed.')
    count = saved['bytes'] if saved else 0
    index = saved['segments'] if saved else 0
    initial = count
    chain = ''
    if saved and (not path.exists() or path.stat().st_size < count):
        raise ValueError('Checkpoint file missing or truncated; recovery stopped.')
    if saved and saved.get('complete'):
        if path.stat().st_size != count:
            raise ValueError('Completed checkpoint size mismatch; file preserved.')
        report(prior + count, j.get('size'), 0)
        return count
    # Ordinary HTTP tracks use the validator-aware direct transfer path.
    if (t["protocol"] in ("http", "https") and not t.get("fragments")
            and not (t.get("n") and matches(urlsplit(t["url"]).hostname, ["googlevideo.com"]))):
        from manager import transfer
        if not saved and path.exists() and path.stat().st_size:
            raise ValueError("Unverified legacy partial file preserved.")
        if not saved:
            marker.write_text(json.dumps(dict(identity=identity, bytes=0, segments=0, complete=False)))
        transfer(t["url"], path, cfg, t.get("headers"),
                 lambda n, total, rate: report(prior+n, j.get("size"), rate), stop)
        count = path.stat().st_size
        if t.get("n") and count != t["n"]:
            raise ValueError("Source size changed; file preserved.")
        temp = marker.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(identity=identity, bytes=count, segments=1, complete=True)))
        os.replace(temp, marker)
        return count
    if path.exists() and not saved and path.stat().st_size:
        raise ValueError('Unverified legacy partial file preserved; safe continuation unavailable.')
    if j.get('live') and count:
        raise ValueError('Live recording cannot safely resume; partial recording preserved.')
    def checkpoint(complete=False):
        out.flush()
        os.fsync(out.fileno())
        temp = marker.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(identity=identity, bytes=count, segments=index, complete=complete, chain=chain)))
        os.replace(temp, marker)
    with path.open('r+b' if path.exists() else 'w+b') as out:
        out.truncate(count)
        out.seek(count)
        if not saved:
            checkpoint()
        for number, (url, span) in enumerate(chunks(t, cfg, j, stop)):
            chain = hashlib.sha256((chain + json.dumps([url, span])).encode()).hexdigest()
            if number < index:
                if number == index - 1 and saved.get('chain') != chain:
                    raise ValueError('Segment list changed; partial data preserved.')
                continue
            if stop.is_set():
                raise Stop()
            headers = dict(t.get('headers') or {})
            if span:
                headers['Range'] = 'bytes=%d-%d' % span
            with fetch(url, cfg, headers) as r:
                check(r)
                if r.headers.get_content_type() in ('text/html', 'application/json', 'application/xhtml+xml'):
                    raise ValueError('The media link returned a web page.')
                expected = int(r.getheader('Content-Length') or 0)
                if span:
                    if r.status == 200 and span[0] == 0 and expected == t['n']:
                        span = None
                    elif r.status != 206 or r.getheader('Content-Range') != 'bytes %d-%d/%d' % (*span, t['n']):
                        raise ValueError('Source refused the requested media range; checkpoint preserved.')
                    else:
                        expected = span[1] - span[0] + 1
                before = count
                if expected > shutil.disk_usage(path.parent).free - 32 * 1024**2:
                    raise ValueError('Insufficient storage.')
                try:
                    while True:
                        if stop.is_set():
                            raise Stop()
                        b = r.read(min(65536, speed or 65536))
                        if not b:
                            break
                        count += len(b)
                        if count > cap:
                            raise ValueError('Source exceeds the size limit in Settings.')
                        out.write(b)
                        if speed and stop.wait(max(0, (count-initial)/speed - (time.monotonic()-started))):
                            raise Stop()
                        report(prior+count, j.get('size'), (count-initial)/max(.01,time.monotonic()-started))
                    if count == before or (expected and count-before != expected):
                        raise OSError('Incomplete segment.')
                except BaseException:
                    # Only fully received segments are safe to reuse.
                    # Retain an incomplete single HTTP stream separately instead of silently discarding it.
                    if not span and not t.get('fragments') and not t['protocol'].startswith('m3u8'):
                        if count > before:
                            out.flush()
                            rescue = path.with_suffix('.unverified.part')
                            if not rescue.exists():
                                shutil.copyfile(path, rescue)
                            raise ValueError('Single-stream interruption; partial file preserved, automatic restart disabled.')
                    out.truncate(before)
                    raise
                index += 1
                checkpoint()
                if (
                    t.get("n")
                    and count == t["n"]
                    and not t.get("fragments")
                    and not t["protocol"].startswith("m3u8")
                ):
                    break
        if not count or (t.get("n") and count != t["n"]):
            raise ValueError("Source size changed or transfer incomplete; checkpoint preserved.")
        checkpoint(True)
    return count


def download(j, stage, cfg, report, stop):
    from adapters import media

    tracks = j["tracks"]

    def refresh():
        validate(j["source"], cfg)
        j["phase"] = "Refreshing link"
        for r in media(j["source"], cfg):
            if [t["fid"] for t in r.get("tracks", [])] == [
                t["fid"] for t in tracks
            ] and r.get("title") == j.get("title"):
                j.update(tracks=r["tracks"], created=time.time(), size=r["size"])
                return r["tracks"]
        raise ValueError(
            "Selected quality is no longer available. Analyze the original link again."
        )

    existing = any(stage.glob("track*.part"))
    if not existing and (time.time() - j.get("created", 0) > 1800 or j.get("attempt")):
        tracks = refresh()
    paths = []
    prior = 0
    for idx, t in enumerate(tracks):
        path = stage / ("track" + str(idx) + ".part")
        paths.append(path)
        j["phase"] = (
            "Recording"
            if j.get("live")
            else "Audio"
            if idx or j.get("kind") == "Audio"
            else "Downloading"
        )
        try:
            prior += receive(t, path, cfg, j, report, stop, prior)
        except ValueError as exc:
            if "HTTP 403:" not in str(exc) or j.get("live"):
                raise
            if any(p.stat().st_size for p in stage.glob("track*.part")):
                raise ValueError("Media link refused or expired; partial tracks preserved. Safe refresh requires matching representation.") from exc
            tracks = refresh()
            # An empty checkpoint can be discarded before retrying a fresh URL.
            path.with_suffix(".checkpoint.json").unlink(missing_ok=True)
            try:
                prior += receive(tracks[idx], path, cfg, j, report, stop, prior)
            except ValueError as fresh_error:
                if "HTTP 403:" in str(fresh_error):
                    raise ValueError(
                        "HTTP 403: media server refused the selected format after one fresh analysis. "
                        "No automatic retries. Check that the public video is available and permitted; "
                        "choose another offered format if appropriate. Partial files preserved."
                    ) from fresh_error
                raise
    if (
        len(paths) == 1
        and tracks[0]["protocol"] in ("http", "https")
        and not tracks[0].get("fragments")
    ):
        return paths[0]
    j.update(phase="Merging", rate=0)
    dest = stage / ("assembled." + j["container"])
    dest.unlink(missing_ok=True)
    convert(paths[0], dest, paths[1] if len(paths) > 1 else "", merge=True, stop=stop)
    return dest
