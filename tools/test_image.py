import unittest, struct, gzip
from image import parse, replace
import ota

def fixture():
    def page(x): return x.ljust(4096,b'\0')
    header=bytearray(4096)
    frag=gzip.compress(b'test',mtime=0)
    struct.pack_into('<8s5I',header,0,b'VNDRBOOT',4,4096,0,0,4+len(frag))
    struct.pack_into('<IIQ4I',header,2096,2128,3,0,216,2,108,3)
    table=struct.pack('<III96s',4,0,1,b'base')+struct.pack('<III96s',len(frag),4,2,b'rescue')
    return bytes(header)+page(b'base'+frag)+page(b'dtb')+page(table)+page(b'cfg')

class Images(unittest.TestCase):
    def test_roundtrip(self):
        raw=fixture()
        new=gzip.compress(b'hello')+bytes(5000)
        out=replace(raw,new)
        self.assertEqual(parse(out).parts,[b'base',new])
        self.assertEqual(replace(out,parse(raw).parts[1]),raw)
    def test_reject(self):
        for offset,value in [(12296,2),(12300+100,0),(2116,99999),(12,0),(8,3),(2100,9999999)]:
            raw=bytearray(fixture())
            struct.pack_into('<I',raw,offset,value)
            with self.assertRaises(ValueError): parse(bytes(raw))
    def test_oversize(self):
        with self.assertRaises(ValueError): replace(fixture(),b'\x1f\x8b'+bytes(5000),20480)
    def test_avb(self):
        with self.assertRaises(ValueError): replace(fixture()+b'AVBf'+bytes(60),gzip.compress(b'new'))
    def test_incremental(self):
        with self.assertRaisesRegex(ValueError,'incremental'): ota.partition(b'\x60\x01')
    def test_compression(self):
        with self.assertRaises(ValueError): replace(fixture(),b'wrong')
