import json
import unittest
from unittest.mock import patch

import updater


class FakeResponse:
    def __init__(self, status, payload=b""):
        self.status = status
        self.payload = payload
        self.closed = False

    def read(self, size=-1):
        return self.payload[:size]

    def getheader(self, name, default=None):
        if name.casefold() == "content-encoding":
            return "identity"
        return default

    def close(self):
        self.closed = True


def release(tag="v0.4.0", assets=None, url=None, prerelease=False):
    return {
        "tag_name": tag,
        "draft": False,
        "prerelease": prerelease,
        "html_url": url or (
            "https://github.com/serugyafahad/VenusDownloader/releases/tag/" + tag
        ),
        "body": "Release notes",
        "assets": assets or [],
    }


class UpdateCheckerTests(unittest.TestCase):
    def test_detects_new_release_and_official_installer(self):
        payload = release(assets=[{
            "name": "Venus-Setup.exe",
            "browser_download_url": (
                "https://github.com/serugyafahad/VenusDownloader/releases/download/"
                "v0.4.0/Venus-Setup.exe"
            ),
        }])
        response = FakeResponse(200, json.dumps(payload).encode())
        with patch("updater.fetch", return_value=response):
            result = updater.check_for_update(current_version="0.3.0")
        self.assertTrue(result["available"])
        self.assertEqual(result["latest_version"], "0.4.0")
        self.assertTrue(result["installer_url"].endswith("Venus-Setup.exe"))
        self.assertTrue(response.closed)

    def test_reports_current_version_as_up_to_date(self):
        response = FakeResponse(200, json.dumps(release("v0.3.0")).encode())
        with patch("updater.fetch", return_value=response):
            result = updater.check_for_update(current_version="0.3.0")
        self.assertFalse(result["available"])
        self.assertTrue(result["release_available"])

    def test_handles_repository_without_a_published_release(self):
        response = FakeResponse(404)
        with patch("updater.fetch", return_value=response):
            result = updater.check_for_update()
        self.assertFalse(result["release_available"])
        self.assertIsNone(result["latest_version"])

    def test_rejects_release_page_outside_official_repository(self):
        response = FakeResponse(200, json.dumps(release(
            url="https://example.com/releases/tag/v0.4.0"
        )).encode())
        with patch("updater.fetch", return_value=response):
            with self.assertRaises(updater.UpdateCheckError):
                updater.check_for_update()

    def test_ignores_installer_assets_outside_official_repository(self):
        payload = release(assets=[{
            "name": "Venus-Setup.exe",
            "browser_download_url": "https://example.com/Venus-Setup.exe",
        }])
        response = FakeResponse(200, json.dumps(payload).encode())
        with patch("updater.fetch", return_value=response):
            result = updater.check_for_update()
        self.assertTrue(result["available"])
        self.assertIsNone(result["installer_url"])
        self.assertEqual(
            result["release_url"],
            "https://github.com/serugyafahad/VenusDownloader/releases/tag/v0.4.0",
        )

    def test_rejects_non_semantic_version_tag(self):
        response = FakeResponse(200, json.dumps(release("latest")).encode())
        with patch("updater.fetch", return_value=response):
            with self.assertRaises(updater.UpdateCheckError):
                updater.check_for_update()

    def test_does_not_offer_prereleases(self):
        response = FakeResponse(200, json.dumps(release(prerelease=True)).encode())
        with patch("updater.fetch", return_value=response):
            with self.assertRaises(updater.UpdateCheckError):
                updater.check_for_update()


    def test_rejects_release_url_with_path_traversal(self):
        response = FakeResponse(200, json.dumps(release(
            url=(
                "https://github.com/serugyafahad/VenusDownloader/releases/tag/"
                "v0.4.0/../../outside"
            )
        )).encode())
        with patch("updater.fetch", return_value=response):
            with self.assertRaises(updater.UpdateCheckError):
                updater.check_for_update()

    def test_ignores_installer_url_with_encoded_path_traversal(self):
        payload = release(assets=[{
            "name": "Venus-Setup.exe",
            "browser_download_url": (
                "https://github.com/serugyafahad/VenusDownloader/releases/download/"
                "v0.4.0/%2e%2e/%2e%2e/Venus-Setup.exe"
            ),
        }])
        response = FakeResponse(200, json.dumps(payload).encode())
        with patch("updater.fetch", return_value=response):
            result = updater.check_for_update()
        self.assertTrue(result["available"])
        self.assertIsNone(result["installer_url"])

if __name__ == "__main__":
    unittest.main()
