"""Desktop network boundary. No proxy, browser, cookie jar or implicit redirects."""

import http.client as http
import ipaddress, re, socket, ssl, unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urljoin, quote, unquote

BLOCK = set(Path(__file__).with_name("domains.txt").read_text().split())
EXPLICIT = re.compile(r"\b(porn\w*|xxx|nsfw|explicit sex|adult videos?|hentai)\b", re.I)
ACTIVE = set(
    "exe msi apk com scr bat cmd ps1 js vbs jar reg iso lnk url dll hta html svg dmg sh xapk docm xlsm".split()
)
GROUPS = {
    k: set(v.split())
    for k, v in {
        "Videos": "mp4 webm mkv mov avi m4v mpg mpeg flv 3gp",
        "Music": "mp3 wav aac m4a flac ogg opus oga",
        "Documents": "pdf doc docx xlsx ppt pptx txt csv epub odt srt vtt ass rtf xls",
        "Images": "jpg jpeg png gif webp bmp avif tif",
        "Archives": "zip rar 7z tar gz bz2 xz tgz",
        "Software": "exe msi apk dmg deb rpm xapk",
    }.items()
}


def group(name):
    return next((k for k, v in GROUPS.items() if ext(name) in v), "Other")


def ext(name):
    return Path(name).suffix.lower()[1:]


def clean(raw):
    s = unicodedata.normalize("NFKC", unquote(str(raw)))
    s = "".join(
        "_" if unicodedata.category(c).startswith("C") or c in '<>:"/\\|?*' else c
        for c in s
    ).strip(" .")
    if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)( *\.|$)", s, re.I):
        s = "_" + s
    if len(s) > 110:
        s = s[:90] + s[-16:]
    return s or "download"


def matches(host, items):
    return any(host == d or host.endswith("." + d) for d in items if d)


def validate(url, cfg):
    if len(url) > 8192 or re.search(r"[\x00-\x20\\\x7f]", url):
        raise ValueError("Use a complete URL without spaces.")
    p = urlsplit(url)
    if (
        p.scheme not in ("http", "https")
        or not p.hostname
        or p.username is not None
        or p.port not in (None, 80, 443)
    ):
        raise ValueError(
            "Use a public HTTP or HTTPS link without credentials or custom ports."
        )
    h = p.hostname.encode("idna").decode().lower().rstrip(".")
    if (
        not re.fullmatch("[a-z0-9.-]+", h)
        or "." not in h
        or matches(h, ["localhost", "internal", "local", "home.arpa", "onion"])
    ):
        raise ValueError("Local or invalid address blocked.")
    if matches(h, cfg.get("blocked", "").lower().split()):
        raise ValueError("Blocked by your domain list.")
    if cfg.get("protect", True) and not matches(
        h, cfg.get("trusted", "").lower().split()
    ):
        if (
            matches(h, BLOCK)
            or EXPLICIT.search(unquote(url).replace("_", " "))
            or "xn--" in h
            or re.search(
                r"(verify-account|secure-login|wallet-recovery|password-reset)",
                url,
                re.I,
            )
        ):
            raise ValueError("Protection blocked a suspect link or filtered domain.")
    return h


def dial(addr, timeout, *args, **kwargs):
    results = socket.getaddrinfo(*addr, type=socket.SOCK_STREAM)
    for _, _, _, _, sa in results:
        ip = ipaddress.ip_address(sa[0])
        if (
            not ip.is_global
            or ip.is_multicast
            or getattr(ip, "ipv4_mapped", None)
            or (
                ip.version == 6
                and (
                    ip.sixtofour
                    or ip.teredo
                    or ip in ipaddress.ip_network("64:ff9b::/96")
                )
            )
        ):
            raise ValueError("Local, reserved or private network blocked.")
    err = OSError("No public network address found.")
    for family, kind, proto, _, sa in results:
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            sock.connect(sa)
            return sock
        except OSError as e:
            sock.close()
            err = e
    raise err


def fetch(url, cfg, headers=None, method="GET", data=None):
    if method not in ("GET", "POST", "HEAD"):
        raise ValueError("Unsupported request.")
    headers = {
        k.title(): v
        for k, v in (headers or {}).items()
        if k.lower()
        in (
            "range",
            "if-range",
            "user-agent",
            "accept",
            "content-type",
            "referer",
            "origin",
            "accept-language",
        )
        or k.lower().startswith("x-youtube-")
    }
    headers.setdefault("User-Agent", "Mozilla/5.0 Venus/0.3")
    for hop in range(6):
        host = validate(url, cfg)
        p = urlsplit(url)
        conn = (http.HTTPSConnection if p.scheme == "https" else http.HTTPConnection)(
            host, p.port, timeout=18
        )
        conn._create_connection = dial
        path = quote(
            (p.path or "/") + ("?" + p.query if p.query else ""),
            safe="/%?=&;,+:@!$'()*~-",
        )
        try:
            conn.request(method, path, data, headers)
            r = conn.getresponse()
        except BaseException:
            conn.close()
            raise
        r.url = url
        if r.status not in (301, 302, 303, 307, 308):
            return r
        location = r.getheader("Location")
        status = r.status
        r.close()
        conn.close()
        if not location:
            raise ValueError("Redirect has no destination.")
        dest = urljoin(url, location)
        if (p.scheme == "https" and urlsplit(dest).scheme != "https") or (
            data and urlsplit(dest).netloc != p.netloc
        ):
            raise ValueError("Suspicious redirect blocked.")
        if urlsplit(dest).netloc != p.netloc:
            headers = {
                k: v
                for k, v in headers.items()
                if k.lower() in ("range", "user-agent", "accept")
            }
        if status == 303 and method != "HEAD" or status in (301, 302) and method == "POST":
            method, data = "GET", None
            headers = {k: v for k, v in headers.items() if k.lower() != "content-type"}
        url = dest
    raise ValueError("Stopped a redirect loop.")


def check(r):
    if r.status in (401, 403, 407, 451):
        raise ValueError(f"HTTP {r.status}: restricted or expired link. Use an authorized public URL.")
    if r.status in (404, 410):
        raise ValueError("File unavailable. Check the link or obtain a fresh one.")
    if r.status >= 500 or r.status == 429:
        raise OSError("The server is busy. Try again later.")
    if r.status not in (200, 206):
        raise ValueError("Unexpected server response HTTP " + str(r.status))
    if r.getheader("Content-Encoding", "identity") != "identity":
        raise ValueError("Unsupported transfer encoding.")
