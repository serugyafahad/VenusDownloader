import tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import adapters, guard, streams, manager

class Stage2(unittest.TestCase):
    def test_public_post_normalization(self):
        self.assertEqual(adapters.normalize('https://www.tiktok.com/@user/video/123?utm_source=copy'), 'https://www.tiktok.com/@user/video/123')
        for u in ('https://cdn.tiktok.com/media?signature=abc','https://vm.tiktok.com/abc/?x=1','https://www.tiktok.com.evil.org/@user/video/123?x=1'):
            self.assertEqual(adapters.normalize(u),u)
    def test_case_insensitive_headers(self):
        self.assertEqual(adapters.media_headers({'User-Agent':'a','Cookie':'secret'},{'user-agent':'b','Referer':'https://example.com/'}), {'User-Agent':'b','Referer':'https://example.com/'})
        conn=MagicMock();conn.getresponse.return_value.status=200
        with patch('guard.http.HTTPSConnection',return_value=conn):
            guard.fetch('https://example.com/a',{}, {'user-agent':'b'})
        self.assertEqual(conn.request.call_args.args[3],{'User-Agent':'b'})
    def test_refusal_stops_after_one_refresh(self):
        t=dict(fid='1',url='https://example.com/a',protocol='https')
        j=dict(tracks=[t],source='https://example.com/post',title='test',created=time.time(),size=10)
        with tempfile.TemporaryDirectory() as d, patch('adapters.media',return_value=[dict(tracks=[t],title='test',size=10)]) as m, patch('streams.receive',side_effect=ValueError('HTTP 403: refused')) as r:
            with self.assertRaisesRegex(ValueError,'after one fresh analysis'):
                streams.download(j,Path(d),{},lambda *a:None,threading.Event())
            m.assert_called_once(); self.assertEqual(r.call_count,2)
    def test_closed_manager_cannot_tick(self):
        with tempfile.TemporaryDirectory() as d:
            m=manager.Manager(Path(d));m.enqueue(adapters.entry('a.mp4','https://example.com/a.mp4'));m.close();m.tick();m.close();self.assertFalse(m.running)
    def test_processing_stop_terminates_child(self):
        import processing, sys
        stop=threading.Event()
        timer=threading.Timer(.25,stop.set);timer.start()
        started=time.monotonic()
        try:
            with self.assertRaises(streams.Stop):
                processing.run([sys.executable,'-c','import time; time.sleep(60)'],stop=stop)
            self.assertLess(time.monotonic()-started,5)
        finally:
            timer.cancel()
