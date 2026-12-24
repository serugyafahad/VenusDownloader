"""Safe, user-initiated checks for official Venus application releases."""

import json
import re
from urllib.parse import unquote, urlsplit

from guard import check, fetch

CURRENT_VERSION = "0.3.0"
REPOSITORY = "serugyafahad/VenusDownloader"
RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
OFFICIAL_RELEASE_PREFIX = f"/{REPOSITORY}/releases/"


class UpdateCheckError(RuntimeError):
    """An update check could not be completed safely."""


def _version(value):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(value).strip())
    if not match:
        raise UpdateCheckError("The latest release has an invalid version tag.")
    return tuple(int(part) for part in match.groups())


def _official_release_url(value, required_prefix):
    try:
        parsed = urlsplit(str(value))
        path = unquote(parsed.path)
        segments = path.split("/")
        return (
            parsed.scheme == "https"
            and parsed.hostname == "github.com"
            and parsed.port is None
            and parsed.username is None
            and parsed.password is None
            and path.startswith(required_prefix)
            and not any(part in (".", "..") for part in segments)
            and "\\" not in path
            and "//" not in path
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


def check_for_update(cfg=None, current_version=CURRENT_VERSION):
    """Return verified release metadata without downloading or installing anything.

    The release JSON is fetched through Venus' public-address and redirect guard.
    Only URLs belonging to this exact GitHub repository are exposed to the UI.
    """
    cfg = dict(cfg or {})
    response = None
    try:
        response = fetch(
            RELEASE_API,
            cfg,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"Venus/{current_version}",
            },
        )
        if response.status == 404:
            return {
                "release_available": False,
                "available": False,
                "current_version": current_version,
                "latest_version": None,
                "release_url": None,
                "installer_url": None,
                "notes": "",
            }
        check(response)
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise UpdateCheckError("The release information is unexpectedly large.")
        release = json.loads(raw.decode("utf-8"))
    except UpdateCheckError:
        raise
    except Exception as exc:
        raise UpdateCheckError(str(exc)) from exc
    finally:
        if response is not None:
            response.close()

    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        raise UpdateCheckError("GitHub did not return a stable Venus release.")
    tag = release.get("tag_name", "")
    latest = _version(tag)
    current = _version(current_version)
    release_url = release.get("html_url", "")
    if (
        not _official_release_url(release_url, OFFICIAL_RELEASE_PREFIX + "tag/")
        or urlsplit(release_url).path.rstrip("/")
        != OFFICIAL_RELEASE_PREFIX + "tag/" + tag
    ):
        raise UpdateCheckError("The release page did not match the official Venus repository.")

    installer_url = None
    assets = release.get("assets", [])
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name", "")).casefold()
            candidate = asset.get("browser_download_url", "")
            if (
                name == "venus-setup.exe"
                and _official_release_url(
                    candidate, OFFICIAL_RELEASE_PREFIX + "download/"
                )
                and unquote(urlsplit(candidate).path).endswith("/Venus-Setup.exe")
            ):
                installer_url = candidate
                break

    return {
        "release_available": True,
        "available": latest > current,
        "current_version": current_version,
        "latest_version": tag.lstrip("v"),
        "release_url": release_url,
        "installer_url": installer_url,
        "notes": str(release.get("body") or "")[:6000],
    }
