import unittest, tempfile, time, socket, threading, os, shutil, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from pathlib import Path
import guard, adapters, manager, processing

DATA = bytes(range(256)) * 2048
url = "http://files.example.org/"


class Server(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "https://bad.doubleclick.net/")
            self.end_headers()
            return
        if self.path == "/gone":
            self.send_error(403)
            return
        if self.path == "/page":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b'<a href="/manual.pdf">A</a><img src="https://doubleclick.net/a.jpg"><script>bad()</script><video src="/movie.mp4"></video>'
            )
            return
        n = int(self.headers.get("Range", "bytes=0-")[6:-1])
        if self.path == "/restart":
            n = 0
        if n:
            self.server.resumed = True
        self.send_response(206 if n else 200)
        if n:
            self.send_header("Content-Range", f"bytes {n}-{len(DATA) - 1}/{len(DATA)}")
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(DATA) - n))
        self.send_header("ETag", '"1"')
        self.end_headers()
        try:
            self.wfile.write(
                DATA[n:65536] if self.path == "/broken" and not n else DATA[n:]
            )
        except OSError:
            pass


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.m = manager.Manager(self.root)
        self.m.cfg.update(folder=str(self.root))
        self.net = patch(
            "guard.dial",
            lambda addr, timeout, *args, **kw: socket.create_connection(
                self.server.server_address, timeout
            ),
        )
        self.net.start()

    def tearDown(self):
        self.net.stop()
        self.m.close()
        self.tmp.cleanup()

    def wait(self):
        self.m.tick()
        for i in range(300):
            if not self.m.running:
                return
            time.sleep(0.01)
        self.fail("timed out")

    def test_private(self):
        self.net.stop()
        for ip in [
            "127.0.0.1",
            "169.254.169.254",
            "10.0.0.1",
            "::1",
            "::ffff:127.0.0.1",
            "224.0.0.1",
        ]:
            with self.assertRaises(ValueError):
                guard.dial((ip, 80), 1)

    def test_guard(self):
        for u in [
            "file:///tmp/a",
            "http://user@site.org",
            "https://pornhub.com/a",
            "http://host.local",
            "https://example.com:8000",
            "http://example.com\\@evil.org",
            "http://bad.bet365.com",
            "https://x.org/nsfw",
        ]:
            with self.assertRaises(ValueError):
                guard.validate(u, {})
        with self.assertRaises(ValueError):
            guard.validate(
                url, dict(trusted="example.org", blocked="files.example.org")
            )
        with self.assertRaises(ValueError):
            adapters.analyze(url + "redirect", {})
        with self.assertRaises(ValueError):
            adapters.analyze(url + "gone", {})

    def test_names(self):
        for s in [
            "../bad.pdf",
            "%2fetc%2fpasswd",
            "aux.txt",
            "C:\\bad",
            "\u202eexe.txt",
            "..",
        ]:
            n = guard.clean(s)
            self.assertNotIn("/", n)
            self.assertNotIn("\\", n)
            self.assertNotIn(":", n)
            self.assertFalse(n.startswith("."))
            self.assertNotEqual(n, "aux.txt")

    def test_media(self):
        from yt_dlp import YoutubeDL

        info = {
            "title": "example",
            "formats": [
                {
                    "url": "https://files.example.org/a.mp4",
                    "protocol": "https",
                    "height": 720,
                    "ext": "mp4",
                },
                {
                    "url": "https://files.example.org/b.mp4",
                    "protocol": "https",
                    "has_drm": True,
                },
            ],
        }
        with patch.object(YoutubeDL, "extract_info", return_value=info):
            rows = adapters.analyze("https://vimeo.com/123", {})
            self.assertEqual(len(rows), 1)
            self.assertIn("720p", rows[0]["label"])

    def test_static(self):
        self.assertEqual(
            {r["name"] for r in adapters.analyze(url + "page", {})},
            {"manual.pdf", "movie.mp4"},
        )

    def test_transfer(self):
        row = adapters.analyze(url + "book.pdf", {})[0]
        self.assertEqual(row["size"], len(DATA))
        j = self.m.enqueue(row)
        with self.assertRaises(ValueError):
            self.m.enqueue(row)
        self.wait()
        self.assertEqual(j["state"], "Completed", j)
        self.assertEqual(Path(j["path"]).read_bytes(), DATA)
        self.assertNotIn("url", j)
        self.m.close()
        self.m = manager.Manager(self.root)
        self.assertEqual(self.m.jobs[j["id"]]["sha"], processing.digest(j["path"]))

    def test_partial(self):
        self.server.resumed = False
        j = self.m.enqueue(adapters.entry("a.pdf", url + "broken"))
        self.wait()
        self.assertEqual(j["state"], "Queued")
        j["when"] = 0
        self.wait()
        self.assertTrue(self.server.resumed)
        self.assertEqual(Path(j["path"]).read_bytes(), DATA)

    def test_resume(self):
        self.m.cfg["speed"] = 128
        j = self.m.enqueue(adapters.entry("b.pdf", url + "restart"))
        self.m.tick()
        time.sleep(0.12)
        self.m.action(j, "Paused")
        self.wait()
        self.assertEqual(j["state"], "Paused")
        self.m.cfg["speed"] = 0
        partial = Path(j["folder"]) / (".cf-" + j["id"]) / "source.part"
        before = partial.read_bytes()
        self.m.action(j, "Queued")
        self.wait()
        self.assertEqual(j["state"], "Failed")
        self.assertEqual(partial.read_bytes(), before)
        self.assertIn("preserved", j["error"])

    def test_queue(self):
        j = self.m.enqueue(adapters.entry("c.pdf", url + "later"), 600)
        self.wait()
        self.assertEqual(j["state"], "Queued")
        self.m.action(j, "Cancelled")
        self.assertNotIn("url", j)
        for i in range(2):
            self.m.enqueue(adapters.entry("d.pdf", url + str(i)))
        self.wait()
        self.assertEqual(len(list(self.root.rglob("*.pdf"))), 2)

    def test_integrity(self):
        j = self.m.enqueue(adapters.entry("bad.pdf", url + "bad", expected="0" * 64))
        self.wait()
        self.assertEqual(j["state"], "Failed")
        self.assertFalse(list(self.root.rglob("*.pdf")))

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_converter(self):
        p = self.root / "tone.wav"
        subprocess.check_call(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=duration=2",
                str(p),
            ]
        )
        for fmt in processing.AUDIO:
            dst = p.with_name("new." + fmt)
            processing.convert(p, dst, length=1, title="Tone")
            self.assertGreater(dst.stat().st_size, 50)
        video = self.root / "test.mp4"
        subprocess.check_call(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=size=160x90:duration=1",
                str(video),
            ]
        )
        processing.convert(video, self.root / "merged.mkv", p, merge=True)
        for fmt in processing.VIDEO:
            processing.convert(self.root / "merged.mkv", self.root / ("new." + fmt))
        sub = self.root / "a.srt"
        sub.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n\n")
        processing.convert(sub, self.root / "a.vtt")
        processing.convert(video, self.root / "captions.mp4", sub)

    def test_ui(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from ui import QApplication, Window

        app = QApplication.instance() or QApplication([])
        w = Window(self.root / "ui")
        try:
            w.show()
            for i in [*range(10), 0]:
                w.go(i)
                app.processEvents()
            w.url.setText(url + "example.pdf")
            w.inspect()
            for _ in range(100):
                app.processEvents()
                w.refresh()
                if w.rows:
                    break
                time.sleep(0.01)
            self.assertTrue(w.download.isEnabled())
            self.assertEqual(w.choice.currentIndex(), 0)
        finally:
            w.shutdown()
            w.close()


if __name__ == "__main__":
    unittest.main()
