import bz2, hashlib, io, lzma, struct, unittest
import ota
from test_image import fixture

def number(v):
    return bytes([v]) if v<128 else bytes([(v&127)|128])+number(v>>7)

def field(tag,value):
    if isinstance(value,int): return number(tag<<3)+number(value)
    return number(tag<<3|2)+number(len(value))+value

def wrapped(kind, *,duplicate=False, missing=False):
    raw=fixture()
    data={0:bytes,1:bz2.compress,8:lzma.compress}[kind](raw)
    extent=field(1,0)+field(2,len(raw)//4096)
    op=field(1,kind)+field(3,len(data))+field(6,extent)+field(8,hashlib.sha256(data).digest())
    info=field(1,len(raw))+field(2,hashlib.sha256(raw).digest())
    part=field(1,b'vendor_boot')+field(7,info)+field(8,op)*(2 if duplicate else 1)
    manifest=field(3,4096)+field(13,part)
    return struct.pack('>4sQQI',b'CrAU',2,len(manifest),0)+manifest+(b'' if missing else data)

class Payload(unittest.TestCase):
    def test_wrong_partition(self):
        with self.assertRaises(ValueError):
            ota.payload(io.BytesIO(wrapped(0)), 'boot')
    def test_named_partition(self):
        raw=wrapped(1).replace(b'vendor_boot',b'vbmeta_test')
        self.assertEqual(ota.payload(io.BytesIO(raw),'vbmeta_test'),fixture())
    def test_full(self):
        for kind in (0,1,8):
            self.assertEqual(ota.payload(io.BytesIO(wrapped(kind))),fixture())
    def test_overlap(self):
        with self.assertRaisesRegex(ValueError,'overlap'):
            ota.payload(io.BytesIO(wrapped(0,duplicate=True)))
    def test_missing(self):
        with self.assertRaisesRegex(ValueError,'hash'):
            ota.payload(io.BytesIO(wrapped(8,missing=True)))
    def test_tamper(self):
        raw=bytearray(wrapped(1))
        raw[-1]^=128
        with self.assertRaisesRegex(ValueError,'hash'):
            ota.payload(io.BytesIO(raw))
    def test_bad_wire(self):
        with self.assertRaises(ValueError): ota.fields(b'\x80'*11)
