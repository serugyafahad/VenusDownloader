import os, tempfile, unittest, threading, time
from pathlib import Path
from unittest.mock import patch
import manager, diagnostics, adapters


class EdgeTests(unittest.TestCase):
    def test_widgets(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from ui import Window, QApplication

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as root:
            w = Window(Path(root))
            w.show()
            try:
                for name in ["Light", "Dark", "Midnight", "AMOLED", "System"]:
                    w.c["theme"] = name
                    w.theme()
                    app.processEvents()
                for i in range(11):
                    w.go(i)
                    app.processEvents()
                    self.assertEqual(w.page, i)
                w.back()
                self.assertEqual(w.page, 9)
                w.go(0)
                w.collapse()
                self.assertLess(w.side.width(), 100)
                w.collapse()
                w.offer([adapters.entry("track.mp3", "https://example.org/track.mp3")])
                self.assertTrue(w.download.isEnabled())
                w.url.setText("not a link")
                self.assertFalse(w.download.isEnabled())
                self.assertFalse(w.rows)
            finally:
                w.shutdown()
                w.close()

    def test_bad_destination(self):
        with tempfile.TemporaryDirectory() as root:
            m = manager.Manager(Path(root))
            dst = Path(root) / "file"
            dst.write_text("example")
            m.cfg.update(folder=str(dst), organize=False)
            j = m.enqueue(adapters.entry("example.pdf", "https://example.org/abc"))
            m.tick()
            for _ in range(100):
                if not m.running:
                    break
                time.sleep(0.01)
            self.assertEqual(j["state"], "Failed")
            self.assertEqual(dst.read_text(), "example")
            m.close()

    def test_live_finish(self):
        import io, streams

        class Response(io.BytesIO):
            status = 200
            url = "https://example.org/list.m3u8"

            def getheader(self, key, default=None):
                return default

        with patch(
            "streams.fetch",
            return_value=Response(
                b"#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:2\n#EXTINF:5,\na.ts\n#EXTINF:5,\nb.ts\n"
            ),
        ):
            j = {"live": True}
            it = streams.hls(
                {"url": Response.url, "headers": {}}, {}, j, threading.Event()
            )
            self.assertEqual(next(it)[0], "https://example.org/a.ts")
            j["finish"] = True
            self.assertEqual(list(it), [])
