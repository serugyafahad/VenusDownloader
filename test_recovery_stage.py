import io, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from email.message import Message
import streams, manager

class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None):
        super().__init__(data); self.status=status; self.headers=Message()
        self.headers['Content-Type']='video/mp4'
        for k,v in (headers or {}).items(): self.headers[k]=str(v)
    def getheader(self,k,default=None): return self.headers.get(k,default)

class RecoveryTests(unittest.TestCase):
    def test_fragment_recovery_and_completed_track(self):
        t=dict(url='https://example.org/media',protocol='http_dash_segments',fid='1',fragments=[{'url':'https://example.org/a'},{'url':'https://example.org/b'}],n=6)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'track0.part'; cfg={'limit':1}; j={'size':6}; stop=threading.Event()
            with patch('streams.fetch',side_effect=[Response(b'abc',headers={'Content-Length':3}),OSError('connection lost')]):
                with self.assertRaises(OSError): streams.receive(t,p,cfg,j,lambda *a:None,stop,0)
            self.assertEqual(p.read_bytes(),b'abc')
            with patch('streams.fetch',return_value=Response(b'def',headers={'Content-Length':3})) as f:
                self.assertEqual(streams.receive(t,p,cfg,j,lambda *a:None,stop,0),6)
                self.assertEqual(f.call_args.args[0],'https://example.org/b'); f.assert_called_once()
            self.assertEqual(p.read_bytes(),b'abcdef')
            with patch('streams.fetch') as f:
                self.assertEqual(streams.receive(t,p,cfg,j,lambda *a:None,stop,0),6); f.assert_not_called()
            with self.assertRaisesRegex(ValueError,'representation changed'):
                streams.receive(dict(t,url='https://example.org/changed'),p,cfg,j,lambda *a:None,stop,0)
    def test_direct_range_refusal_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'source.part'; p.write_bytes(b'abc'); p.with_suffix('.validator').write_text('"v1"')
            with patch('manager.fetch',return_value=Response(b'abcdef',headers={'Content-Length':6,'ETag':'"v1"'})):
                with self.assertRaisesRegex(ValueError,'preserved'): manager.transfer('https://example.org/a',p,{},None,lambda *a:None,threading.Event())
            self.assertEqual(p.read_bytes(),b'abc')
    def test_http_track_resume(self):
        t=dict(url='https://example.org/video',protocol='https',fid='1',n=6)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'track0.part'; cfg={'limit':1}; j={'size':6}; stop=threading.Event()
            with patch('manager.fetch',return_value=Response(b'abc',headers={'Content-Length':6,'ETag':'"v1"'})):
                with self.assertRaises(OSError): streams.receive(t,p,cfg,j,lambda *a:None,stop,0)
            with patch('manager.fetch',return_value=Response(b'def',206,{'Content-Length':3,'Content-Range':'bytes 3-5/6','ETag':'"v1"'})) as f:
                self.assertEqual(streams.receive(t,p,cfg,j,lambda *a:None,stop,0),6)
                self.assertEqual(f.call_args.args[2]['Range'],'bytes=3-')
            self.assertEqual(p.read_bytes(),b'abcdef')
