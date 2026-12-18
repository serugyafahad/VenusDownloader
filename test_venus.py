import tempfile, subprocess, os, sys, sqlite3, json, shutil, threading, time, unittest, socket, functools
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from test_streams import Handler
import storage, adapters, manager, processing, diagnostics
from yt_dlp import YoutubeDL


class VenusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Venus • Δ 资料"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_corrupt(self):
        (self.root / "state.db").write_bytes(b"damaged" * 400)
        m = manager.Manager(self.root)
        self.assertEqual(m.cfg["slots"], 2)
        m.close()
        self.assertTrue(list(self.root.glob("recovered-*")))

    def test_migration(self):
        prev = self.root.parent / "ClearFetch"
        m = manager.Manager(prev)
        m.save("settings", dict(slots=4, scanner="bad", clipboard=True))
        m.close()
        before = processing.digest(prev / "state.db")
        storage.migrate(self.root)
        m = manager.Manager(self.root)
        self.assertEqual(m.cfg["slots"], 4)
        self.assertFalse(m.cfg["clipboard"])
        self.assertNotIn("scanner", m.cfg)
        m.close()
        self.assertEqual(before, processing.digest(prev / "state.db"))

    def test_missing_dependency(self):
        with patch.object(processing, "tool", return_value=None):
            with self.assertRaisesRegex(ValueError, "FFprobe"):
                processing.probe("x")

    def test_redact(self):
        self.assertNotIn(
            "secret",
            diagnostics.redact(
                "https://example.org/?token=secret Authorization: secret"
            ),
        )

    def test_metadata(self):
        track = dict(
            url="https://media.example.org/a",
            format_id="1",
            protocol="m3u8_native",
            height=720,
            ext="mp4",
            acodec="aac",
        )
        with patch.object(
            YoutubeDL,
            "extract_info",
            return_value=dict(
                title="Playlist",
                entries=[
                    dict(title="Show", is_live=True, formats=[track]),
                    dict(title="Replay", was_live=True, formats=[track]),
                ],
            ),
        ):
            rows = adapters.media("https://www.youtube.com/playlist?list=test", {})
            self.assertEqual([r["broadcast"] for r in rows], ["Live", "Replay"])
            self.assertEqual(rows[0]["playlist"], "Playlist")
        with patch.object(
            YoutubeDL, "extract_info", return_value={"live_status": "is_upcoming"}
        ):
            with self.assertRaisesRegex(ValueError, "not started"):
                adapters.media("https://www.youtube.com/", {})

    def test_gui_launch(self):
        script = """from PySide6.QtCore import QTimer
import app,sys
from pathlib import Path
app.ROOT=Path(sys.argv[1])
from welcome import Welcome
from ui import Window
calls=[]
for cls in (Welcome,Window):
 def show(w,cls=cls,orig=cls.show):
  calls.append(cls.__name__);orig(w)
  if cls is Window:QTimer.singleShot(150,w.close)
 cls.show=show
app.start()
assert calls==['Welcome','Window'],calls
"""
        subprocess.run(
            [sys.executable, "-c", script, str(self.root)],
            check=True,
            env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
            timeout=25,
        )

    def test_web_media(self):
        root = self.root
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(Handler, directory=str(root))
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        m = manager.Manager(root)
        m.cfg["folder"] = str(root / "Output")
        try:
            with patch(
                "guard.dial",
                lambda addr, timeout, *a, **kw: socket.create_connection(
                    server.server_address, timeout
                ),
            ):
                for suffix, source, kind in [
                    ("mp3", "sine=duration=1", "audio"),
                    ("mp4", "color=size=160x90:duration=1", "video"),
                ]:
                    f = root / ("test." + suffix)
                    subprocess.run(
                        [
                            diagnostics.tool("ffmpeg"),
                            "-loglevel",
                            "error",
                            "-f",
                            "lavfi",
                            "-i",
                            source,
                            str(f),
                        ],
                        check=True,
                    )
                    row = adapters.analyze("http://media.example.org/" + f.name, {})[0]
                    row["name"] = "Δ 音乐 " + f.name
                    j = m.enqueue(row)
                    m.tick()
                    for n in range(200):
                        if not m.running:
                            break
                        time.sleep(0.02)
                    self.assertEqual(j["state"], "Completed", j["error"])
                    processing.probe(j["path"], kind)
                (root / "fake.mp4").write_bytes(b"not a video")
                j = m.enqueue(
                    adapters.analyze("http://media.example.org/fake.mp4", {})[0]
                )
                m.tick()
                for n in range(200):
                    if not m.running:
                        break
                    time.sleep(0.02)
                self.assertEqual(j["state"], "Failed")
                m.cfg["limit"] = 0
                with patch(
                    "shutil.disk_usage",
                    return_value=shutil._ntuple_diskusage(100, 100, 0),
                ):
                    with self.assertRaisesRegex(ValueError, "storage"):
                        manager.transfer(
                            "http://media.example.org/test.mp3",
                            root / "x.part",
                            m.cfg,
                            {},
                            lambda *a: None,
                            threading.Event(),
                        )
        finally:
            m.close()
            server.shutdown()
            server.server_close()

    def test_diagnostics(self):
        diagnostics.media_test()
        diagnostics.extraction_test()

    def test_frame(self):
        src = self.root / "Δ.mp4"
        dst = self.root / "snapshot.jpg"
        subprocess.run(
            [
                diagnostics.tool("ffmpeg"),
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=size=160x90:duration=1",
                str(src),
            ],
            check=True,
        )
        processing.snapshot(src, dst, 0)
        self.assertTrue(dst.stat().st_size)
        events = []
        processing.convert(
            src, self.root / "retitled.mkv", title="test", progress=events.append
        )
        self.assertEqual(events[-1], 100)
