import io, mimetypes
from bs4 import BeautifulSoup
from guard import *


SITES = "youtube.com youtu.be facebook.com fb.watch instagram.com tiktok.com twitter.com x.com reddit.com redd.it vimeo.com dailymotion.com dai.ly pinterest.com pin.it soundcloud.com t.me archive.org drive.google.com dropbox.com".split()


def size(n):
    if n is None:
        return "Size unknown"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return "Over 1 PB"


def entry(name, url, n=None, label="Original", **extras):
    return dict(name=clean(name), url=url, size=n, label=label, **extras)


def direct(url, cfg):
    with fetch(url, cfg) as r:
        check(r)
        typ = r.headers.get_content_type()
        # Windows MIME registries do not consistently identify .mpd as DASH.
        # Prefer the manifest extension as well as the response MIME type.
        manifest_ext = ext(urlsplit(r.url).path) in ("mpd", "m3u8")
        if manifest_ext or typ in (
            "application/dash+xml",
            "application/vnd.apple.mpegurl",
            "application/x-mpegurl",
            "audio/mpegurl",
        ):
            r.close()
            return media(url, cfg)
        if typ not in ("text/html", "application/xhtml+xml"):
            if typ in (
                "application/dash+xml",
                "application/vnd.apple.mpegurl",
                "application/x-mpegurl",
                "application/json",
                "application/javascript",
            ):
                raise ValueError(
                    "This link returns a manifest or script. Try a direct media URL."
                )
            name = (
                r.headers.get_filename()
                or urlsplit(r.url).path.split("/")[-1]
                or "download"
            )
            if not ext(name):
                name += mimetypes.guess_extension(typ) or ".bin"
            return [
                entry(
                    name,
                    url,
                    int(r.getheader("Content-Length"))
                    if r.getheader("Content-Length")
                    else None,
                )
            ]
        soup = BeautifulSoup(r.read(2_000_000), "html.parser")
        if cfg.get("protect", True) and EXPLICIT.search(
            soup.title.get_text() if soup.title else ""
        ):
            raise ValueError("Page title filtered by protection.")
        links = {}
        for tag in soup.select(
            'video[src],audio[src],source[src],track[src],a[href],img[src],meta[property="og:video"],meta[property="og:audio"],meta[property="og:image"]'
        ):
            link = urljoin(
                r.url, tag.get("href") or tag.get("src") or tag.get("content") or ""
            )
            try:
                validate(link, cfg)
            except ValueError:
                continue
            name = clean(urlsplit(link).path.split("/")[-1])
            if (
                group(name) == "Other"
                and not tag.has_attr("download")
                and tag.name in ("img", "a")
            ):
                continue
            if ext(name) in ("m3u8", "mpd"):
                continue
            if tag.name == "img" and re.search(
                r"logo|pixel|banner|tracker|advert|/ads/", link, re.I
            ):
                continue
            links[link] = entry(
                name, link, label=group(name) + " · " + urlsplit(link).hostname
            )
            if len(links) >= 100:
                break
        if not links:
            raise ValueError(
                "No public resources found. Use a direct file link. Login, DRM and script-only pages are unsupported."
            )
        return list(links.values())


import shutil, time, os
from urllib.parse import parse_qs
import guard


def normalize(url):
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        match = re.search(r'https?://[^\s<>"]+', url)
        if match:
            url = match[0].rstrip(".,);")
        elif re.match(r"^[\w.-]+\.[a-zA-Z]{2,}/", url):
            url = "https://" + url
    p = urlsplit(url)
    if (
        p.hostname
        in (
            "youtu.be",
            "www.youtube.com",
            "youtube.com",
            "music.youtube.com",
            "m.youtube.com",
            "www.youtube-nocookie.com",
        )
        and not p.username
        and not p.password
        and p.scheme in ("http", "https")
    ):
        vid = (
            (parse_qs(p.query).get("v") or [""])[0]
            if p.path == "/watch"
            else p.path.split("/")[-1]
            if p.hostname == "youtu.be"
            or p.path.startswith(("/live/", "/shorts/", "/embed/", "/v/"))
            else ""
        )
        if re.fullmatch("[a-zA-Z0-9_-]{11}", vid):
            return "https://www.youtube.com/watch?v=" + vid
    # Only canonical public post URLs: never rewrite a signed CDN URL.
    if (p.hostname in ("www.tiktok.com", "tiktok.com", "m.tiktok.com")
            and p.scheme in ("http", "https") and not p.username and not p.password
            and p.port in (None, 80, 443)
            and re.fullmatch(r"/@[^/]+/video/[0-9]+/?", p.path)):
        return "https://www.tiktok.com" + p.path.rstrip("/")
    return url


def media_headers(*sources):
    allowed = {"user-agent", "referer", "origin", "accept", "accept-language"}
    result = {}
    for source in sources:
        for k, v in (source or {}).items():
            if k.lower() in allowed and isinstance(v, str) and not any(c in v for c in "\r\n"):
                result[k.title()] = v
    return result


def engine(cfg):
    import yt_dlp
    import urllib.request as u
    from yt_dlp.networking import _urllib as net

    class Handler(net.HTTPHandler):
        def do_open(self, creator, req, **kwargs):
            validate(req.full_url, cfg)

            def create(*a, **kw):
                conn = creator(*a, **kw)
                conn._create_connection = guard.dial
                return conn

            return super().do_open(create, req, **kwargs)

    class Redirect(net.RedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            validate(newurl, cfg)
            if req.type == "https" and urlsplit(newurl).scheme != "https":
                raise ValueError("Blocked insecure redirect.")
            if req.data and req.host != urlsplit(newurl).netloc:
                raise ValueError("Blocked form redirect.")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    class PublicRH(net.UrllibRH):
        _SUPPORTED_URL_SCHEMES = ("http", "https")

        def _create_instance(self, proxies, cookiejar, legacy_ssl_support=None):
            # Only these network handlers participate. Never inherit FTP, file or proxy handlers.
            opener = u.OpenerDirector()
            for obj in (
                Handler(context=self._make_sslcontext()),
                u.HTTPCookieProcessor(cookiejar),
                u.UnknownHandler(),
                u.HTTPDefaultErrorHandler(),
                u.HTTPErrorProcessor(),
                Redirect(),
            ):
                opener.add_handler(obj)
            return opener

    class Public(yt_dlp.YoutubeDL):
        def build_request_director(self, *a, **kw):
            return super().build_request_director([PublicRH])

    class Log:
        def __init__(self):
            self.messages = []

        def debug(self, msg):
            pass

        def warning(self, msg):
            self.messages.append("WARNING: " + str(msg)[:500])

        def error(self, msg):
            self.messages.append("ERROR: " + str(msg)[:500])

    from diagnostics import tool

    deno = tool("deno")
    logger = Log()
    options = dict(
        quiet=True,
        logger=logger,
        cachedir=False,
        proxy="",
        noplaylist=True,
        playlistend=20,
        ignoreerrors=False,
        socket_timeout=22,
        remote_components={"ejs:github"},
        extractor_retries=2,
        skip_download=True,
        check_formats=False,
        fixup="never",
        compat_opts={"no-certifi"},
        allow_unplayable_formats=False,
    )
    # Do not pass an empty js_runtimes mapping: yt-dlp's built-in Deno
    # default is useful when Venus has not bundled a private runtime path.
    if deno:
        options["js_runtimes"] = {"deno": {"path": deno}}
    ydl = Public(options)
    ydl._venus_logger = logger
    return ydl


def media(url, cfg):
    with engine(cfg) as y:
        try:
            info = y.extract_info(url, download=False)
        except Exception as error:
            messages = getattr(getattr(y, "_venus_logger", None), "messages", [])
            details = "\n".join(messages[-5:])
            if details:
                raise ValueError(
                    str(error)[:700] + "\nExtractor diagnostics:\n" + details
                ) from error
            raise
        if not info:
            return []
        rows = []
        for item in info.get("entries") or [info]:
            if (
                not item
                or item.get("has_drm")
                or item.get("availability")
                in ("private", "premium_only", "subscriber_only", "needs_auth")
            ):
                continue
            if item.get("live_status") == "is_upcoming":
                raise ValueError("This broadcast has not started yet.")
            title = clean(item.get("title") or "media")[:75]
            if cfg.get("protect", True) and (
                EXPLICIT.search(title) or (item.get("age_limit") or 0) >= 18
            ):
                raise ValueError(
                    "Protection filtered this title or age-restricted media."
                )

            def safe(f):
                try:
                    validate(f["url"], cfg)
                except (ValueError, KeyError, TypeError):
                    return False
                return (
                    not f.get("has_drm")
                    and f.get("protocol")
                    in ("http", "https", "m3u8", "m3u8_native", "http_dash_segments")
                    and f.get("ext")
                    in (
                        "mp4",
                        "webm",
                        "mov",
                        "m4a",
                        "mp3",
                        "opus",
                        "ogg",
                        "flac",
                        "wav",
                        "aac",
                        "mkv",
                        "ts",
                        "flv",
                        "3gp",
                    )
                )

            choices = [f for f in reversed(item.get("formats") or [item]) if safe(f)]
            live = bool(item.get("is_live"))
            audio = [
                f
                for f in choices
                if f.get("vcodec") == "none" and f.get("acodec") != "none"
            ]

            def track(f):
                frag = f.get("fragments")
                if frag and not isinstance(frag, list):
                    from itertools import islice

                    frag = list(islice(frag, 25001))
                if frag and len(frag) > 25000:
                    raise ValueError(
                        "This playlist is too large for the local segment limit."
                    )
                return dict(
                    url=f["url"],
                    headers=media_headers(item.get("http_headers"), f.get("http_headers")),
                    protocol=f["protocol"],
                    fragments=frag,
                    base=f.get("fragment_base_url"),
                    fid=str(f.get("format_id") or "default"),
                    n=f.get("filesize"),
                    ext=f["ext"],
                )

            available = {}
            for f in choices:
                only = f in audio
                silent = f.get("acodec") == "none"
                if silent and f.get("vcodec") == "none":
                    continue
                if live and (not f["protocol"].startswith("m3u8") or silent):
                    continue
                if silent and not audio:
                    continue
                partner = (
                    next(
                        (
                            a
                            for a in audio
                            if a["ext"] == ("m4a" if f["ext"] == "mp4" else "webm")
                        ),
                        audio[0] if audio else None,
                    )
                    if silent
                    else None
                )
                tracks = [track(f)] + ([track(partner)] if partner else [])
                height = f.get("height") or 0
                quality = str(height) + "p" if height else "Original"
                rate = round(f.get("abr") or f.get("tbr") or 0)
                suffix = f["ext"]
                if partner and (suffix, partner["ext"]) not in (
                    ("mp4", "m4a"),
                    ("webm", "webm"),
                ):
                    suffix = "mkv"
                if live:
                    suffix = "mkv"
                if suffix in ("flv", "ts", "3gp") and (
                    partner or f["protocol"] not in ("http", "https")
                ):
                    suffix = "mkv"
                kind = "Audio" if only else "Video"
                desc = (
                    (str(rate) + " kbps" if rate else "Original") if only else quality
                )
                total = (
                    sum(t["n"] for t in tracks) if all(t["n"] for t in tracks) else None
                )
                name = title + "." + suffix
                label = (
                    ("LIVE  ·  " if live else "")
                    + desc
                    + "  ·  "
                    + suffix.upper()
                    + "  ·  "
                    + (
                        "Audio"
                        if only
                        else "Video + audio"
                        if partner or f.get("acodec") not in (None, "none")
                        else "Video"
                    )
                )
                if total:
                    label += "  ·  " + size(total)
                row = entry(
                    name,
                    f["url"],
                    total,
                    label,
                    source=item.get("webpage_url") or url,
                    kind=kind,
                    container=suffix,
                    tracks=tracks,
                    title=title,
                    height=height,
                    live=live,
                    created=time.time(),
                    thumb=item.get("thumbnail"),
                    duration=item.get("duration"),
                    creator=item.get("channel") or item.get("uploader"),
                    published=item.get("upload_date"),
                    captions=len(item.get("subtitles") or {}),
                    playlist=item.get("playlist_title")
                    or (info.get("title") if info.get("entries") else None),
                    broadcast="Live"
                    if live
                    else "Replay"
                    if item.get("was_live")
                    or item.get("live_status") in ("was_live", "post_live")
                    else "",
                    estimate=sum(
                        (x.get("filesize") or x.get("filesize_approx") or 0)
                        for x in ([f, partner] if partner else [f])
                    )
                    if all(
                        x.get("filesize") or x.get("filesize_approx")
                        for x in ([f, partner] if partner else [f])
                    )
                    else None,
                )
                key = (
                    kind,
                    desc,
                    suffix,
                    f.get("language") or "",
                    f.get("format_id") if desc == "Original" else "",
                )
                rank = (
                    f["protocol"] in ("http", "https"),
                    str(f.get("vcodec")).startswith("avc"),
                    not silent,
                    rate,
                )
                if key not in available or rank > available[key][0]:
                    available[key] = (rank, row)

            def sort(r):
                h = r["height"]
                return (r["kind"] != "Video", h > 1080, -h, r["name"].endswith(".webm"))

            rows.extend(sorted((v[1] for v in available.values()), key=sort)[:80])
            for lang, subs in (item.get("subtitles") or {}).items():
                for s in subs:
                    if s.get("url", "").startswith("https://") and s.get("ext") in (
                        "vtt",
                        "srt",
                        "ass",
                    ):
                        rows.append(
                            entry(
                                title + "." + lang + "." + s["ext"],
                                s["url"],
                                label="Captions · " + lang,
                                kind="Extras",
                            )
                        )
                        break
            if (
                rows
                and item.get("thumbnail", "")
                and item["thumbnail"].startswith("https://")
            ):
                rows.append(
                    entry(
                        title + ".jpg",
                        item["thumbnail"],
                        label="Cover image",
                        kind="Extras",
                    )
                )
        return rows


def analyze(url, cfg):
    url = normalize(url)
    h = validate(url, cfg)
    path = urlsplit(url).path
    is_media_file = group(path) != "Other" or ext(path) in ("m3u8", "mpd")
    if is_media_file and not matches(h, ["youtube.com", "youtu.be"]):
        return direct(url, cfg)

    known = matches(h, SITES) or ext(path) in ("m3u8", "mpd")
    if not known and group(path) == "Other":
        from yt_dlp.extractor import gen_extractor_classes
        known = any(
            cls.ie_key() != "Generic" and cls.suitable(url)
            for cls in gen_extractor_classes()
        )

    extractor_error = ""
    static_error = ""

    # Known providers get their dedicated extractor first. For an unknown
    # website, inspect ordinary HTML links first so a generic extractor cannot
    # mistake the page itself for a downloadable media file. If static
    # discovery finds nothing, let yt-dlp's Generic extractor try the page.
    if known:
        try:
            rows = media(url, cfg)
            if rows:
                return rows
        except Exception as error:
            extractor_error = re.sub(
                r"https?://\S+", "[link]", str(error)
            )[:1000]

    try:
        files = direct(url, cfg)
        if files:
            return files
    except Exception as error:
        static_error = re.sub(
            r"https?://\S+", "[link]", str(error)
        )[:1000]

    if not known and group(path) == "Other":
        try:
            rows = media(url, cfg)
            if rows:
                return rows
        except Exception as error:
            extractor_error = re.sub(
                r"https?://\S+", "[link]", str(error)
            )[:1000]

    details = "\n".join(
        value for value in (extractor_error, static_error) if value
    )
    message = "No downloadable public media or direct files were found."
    if re.search(
        r"403|sign in|login|bot|private|restricted|age.?limit|members.only",
        details,
        re.I,
    ):
        message = (
            "The site requires access Venus cannot provide, or refused this "
            "public request. Private, paid, age-restricted and DRM-protected "
            "content is not supported."
        )
    elif re.search(
        r"timed out|connection|resolve|network|name resolution|TLS|SSL",
        details,
        re.I,
    ):
        message = "Venus could not reach the source. Check the network and retry."
    elif "broadcast" in details.lower():
        message = "The broadcast has not started yet."
    elif "DRM" in details:
        message = "Protected media cannot be saved."

    raise ValueError(
        message + ("\nExtractor details: " + details if details else "")
    )
