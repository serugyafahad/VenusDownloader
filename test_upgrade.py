import unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch, MagicMock
import manager, adapters, guard

class UpgradeTests(unittest.TestCase):
    def test_direct_without_extractor(self):
        with patch('adapters.direct', return_value=['direct']) as direct:
            self.assertEqual(adapters.analyze('https://example.com/a.mp4', {}), ['direct'])
            direct.assert_called_once()

    def test_recover_active_job(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            m = manager.Manager(root)
            j = m.enqueue(adapters.entry('a.mp4','https://example.com/a.mp4'))
            j.update(state='Active', requested='Cancelled', finish=True, rate=100)
            m.save(j['id'], j)
            key=j['id']; m.close()
            m=manager.Manager(root)
            try:
                j=m.jobs[key]
                self.assertEqual(j['state'],'Queued')
                self.assertNotIn('requested',j)
                self.assertNotIn('finish',j)
                self.assertEqual(json.loads(m.db.execute('select data from store where id=?',(key,)).fetchone()[0])['state'],'Queued')
            finally: m.close()

    def test_invalid_range(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'source.part'; p.write_bytes(b'abc'); p.with_suffix('.validator').write_text('"a"')
            r=MagicMock(); r.__enter__.return_value=r; r.status=206
            r.headers.get_content_type.return_value='video/mp4'
            headers={'Content-Length':'2','Content-Range':'bytes 3-4/10','ETag':'"a"','Content-Encoding':'identity'}
            r.getheader.side_effect=lambda k,default=None: headers.get(k,default)
            with patch('manager.fetch',return_value=r):
                with self.assertRaises(OSError): manager.transfer('https://example.com/a.mp4',p,{},None,lambda *a:None,MagicMock())
            self.assertFalse(p.with_suffix('.validator').exists())
            self.assertEqual(p.read_bytes(),b'abc')

    def test_redirect_without_location(self):
        conn=MagicMock(); r=conn.getresponse.return_value; r.status=302; r.getheader.return_value=None
        with patch('guard.http.HTTPSConnection',return_value=conn):
            with self.assertRaisesRegex(ValueError,'no destination'): guard.fetch('https://example.com',{})
        conn.close.assert_called_once()

    def test_post_redirect_switches_to_get(self):
        first, second=MagicMock(),MagicMock()
        first.getresponse.return_value.status=303
        first.getresponse.return_value.getheader.return_value='/next'
        second.getresponse.return_value.status=200
        with patch('guard.http.HTTPSConnection',side_effect=[first,second]):
            guard.fetch('https://example.com/start',{}, {'Content-Type':'text/plain'},'POST',b'body')
        self.assertEqual(second.request.call_args.args[:3],('GET','/next',None))
        first.close.assert_called_once()
