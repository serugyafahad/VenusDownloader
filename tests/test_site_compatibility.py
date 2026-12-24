import unittest
from unittest.mock import patch

import adapters


class SiteCompatibilityTests(unittest.TestCase):
    def test_unknown_public_site_uses_generic_extractor_after_static_fallback(self):
        row = {"name": "video.mp4", "url": "https://cdn.example.org/video.mp4", "label": "Original"}
        calls = []
        with (
            patch.object(adapters, "validate", return_value="example.org"),
            patch.object(adapters, "group", return_value="Other"),
            patch.object(adapters, "direct", side_effect=lambda *a: calls.append("static") or []),
            patch.object(adapters, "media", side_effect=lambda *a: calls.append("extractor") or [row]) as extract,
        ):
            result = adapters.analyze("https://example.org/watch/123", {})
        self.assertEqual(result, [row])
        self.assertEqual(calls, ["static", "extractor"])
        extract.assert_called_once()

    def test_static_fallback_is_used_when_extractor_does_not_support_site(self):
        row = {"name": "document.pdf", "url": "https://example.org/document.pdf", "label": "Original"}
        with (
            patch.object(adapters, "validate", return_value="example.org"),
            patch.object(adapters, "group", return_value="Other"),
            patch.object(adapters, "media", side_effect=RuntimeError("No suitable extractor")),
            patch.object(adapters, "direct", return_value=[row]),
        ):
            result = adapters.analyze("https://example.org/page", {})
        self.assertEqual(result, [row])

    def test_extractor_failure_is_not_hidden_when_static_fallback_also_fails(self):
        with (
            patch.object(adapters, "validate", return_value="example.org"),
            patch.object(adapters, "group", return_value="Other"),
            patch.object(adapters, "media", side_effect=RuntimeError("HTTP 403 challenge failed")),
            patch.object(adapters, "direct", side_effect=ValueError("No public resources")),
        ):
            with self.assertRaisesRegex(ValueError, "403|refused"):
                adapters.analyze("https://example.org/watch/123", {})


    def test_dash_manifest_extension_overrides_generic_mime_type(self):
        class Headers:
            def get_content_type(self):
                return "application/octet-stream"

        class Response:
            url = "https://example.org/list.mpd"
            headers = Headers()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def close(self):
                pass

        row = {"name": "video.mp4", "kind": "Video"}
        with (
            patch.object(adapters, "fetch", return_value=Response()),
            patch.object(adapters, "check"),
            patch.object(adapters, "media", return_value=[row]) as extract,
        ):
            self.assertEqual(adapters.direct("https://example.org/list.mpd", {}), [row])
        extract.assert_called_once_with("https://example.org/list.mpd", {})

    def test_youtube_short_link_normalizes_to_watch_url(self):
        self.assertEqual(
            adapters.normalize("https://youtu.be/abcdefghijk?t=15"),
            "https://www.youtube.com/watch?v=abcdefghijk",
        )


if __name__ == "__main__":
    unittest.main()
