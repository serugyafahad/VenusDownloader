import os, threading, unittest, subprocess, tempfile, shutil, functools, socket, json
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from unittest.mock import patch
import adapters, guard, streams
from manager import Manager
from yt_dlp import YoutubeDL


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class MediaTests(unittest.TestCase):
    def test_links(self):
        for x in (
            "youtube.com/live/",
            "https://youtu.be/",
            "https://m.youtube.com/shorts/",
            "Watch here https://www.youtube.com/embed/",
        ):
            self.assertEqual(
                adapters.normalize(x + "mxa-UtfD0zE?si=abc"),
                "https://www.youtube.com/watch?v=mxa-UtfD0zE",
            )

    def test_blocked(self):
        with adapters.engine({}) as e:
            for url in (
                "https://ads.doubleclick.net/a",
                "http://127.0.0.1/",
                "file:///private",
            ):
                with self.assertRaises(Exception):
                    e.urlopen(url)

    def test_range(self):
        t = dict(n=9 * 1024**2, url="https://test.googlevideo.com/x", protocol="https")
        self.assertEqual(
            [span for _, span in streams.chunks(t, {}, {}, threading.Event())],
            [(0, 8388607), (8388608, 9437183)],
        )

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires media tools"
    )
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()

            def ff(*args):
                subprocess.check_call(["ffmpeg", "-loglevel", "error", *args], cwd=root)

            ff("-f", "lavfi", "-i", "color=size=160x90:duration=2", "-g", "12", "v.mp4")
            ff("-f", "lavfi", "-i", "sine=duration=2", "a.m4a")
            ff(
                "-i",
                "v.mp4",
                "-i",
                "a.m4a",
                "-c",
                "copy",
                "-f",
                "hls",
                "-hls_time",
                "1",
                "list.m3u8",
            )
            ff("-i", "v.mp4", "-i", "a.m4a", "-c", "copy", "-f", "dash", "list.mpd")
            srv = ThreadingHTTPServer(
                ("127.0.0.1", 0), functools.partial(Handler, directory=td)
            )
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            source = "http://example.org/"
            m = Manager(root / "state")
            m.cfg["folder"] = str(root / "output")

            def verify(row):
                j = m.enqueue(row)
                event = threading.Event()
                m.running[j["id"]] = event
                m.work(j, event, m.cfg)
                self.assertEqual(j["state"], "Completed", j.get("error"))
                out = json.loads(
                    subprocess.check_output(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_streams",
                            "-of",
                            "json",
                            j["path"],
                        ]
                    )
                )
                self.assertEqual(
                    {s["codec_type"] for s in out["streams"]}, {"audio", "video"}
                )

            try:
                with patch(
                    "guard.dial",
                    lambda addr, timeout, *a, **kw: socket.create_connection(
                        srv.server_address, timeout
                    ),
                ):
                    tracks = [
                        dict(
                            url=source + "v.mp4",
                            format_id="137",
                            protocol="http",
                            height=1080,
                            ext="mp4",
                            acodec="none",
                            vcodec="avc1",
                        ),
                        dict(
                            url=source + "a.m4a",
                            format_id="140",
                            protocol="http",
                            ext="m4a",
                            vcodec="none",
                            acodec="aac",
                        ),
                    ]
                    with patch.object(
                        YoutubeDL,
                        "extract_info",
                        return_value=dict(title="test", formats=tracks),
                    ):
                        row = adapters.analyze(
                            "https://www.youtube.com/live/mxa-UtfD0zE", {}
                        )[0]
                    verify(row)
                    for name in ("list.m3u8", "list.mpd"):
                        with self.subTest(name=name):
                            rows = adapters.analyze(source + name, {})
                            verify(next(r for r in rows if r.get("kind") == "Video"))
                    (root / "encrypted.m3u8").write_text(
                        '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="secret"\nexample.ts'
                    )
                    with self.assertRaisesRegex(ValueError, "Encrypted"):
                        list(
                            streams.hls(
                                dict(url=source + "encrypted.m3u8", headers={}),
                                {},
                                {},
                                threading.Event(),
                            )
                        )
            finally:
                m.close()
                srv.shutdown()
                srv.server_close()
