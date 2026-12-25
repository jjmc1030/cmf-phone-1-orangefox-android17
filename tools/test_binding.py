import tempfile, unittest
from pathlib import Path
from test_image import fixture
from image import digest, parse
from binding import bind, verify_binding

class Binding(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'recovery'
        self.data=fixture()
        self.key=digest(self.data)
        self.frag=parse(self.data).parts[1]
    def test_ok(self):
        bind(self.path,self.key,self.frag)
        self.assertEqual(verify_binding(self.path,self.key),self.frag)
    def test_cross_rom(self):
        bind(self.path,self.key,self.frag)
        with self.assertRaises(ValueError):
            verify_binding(self.path,'1'*64)
    def test_modified_fragment(self):
        bind(self.path,self.key,self.frag)
        self.path.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            verify_binding(self.path,self.key)
    def test_unknown_origin(self):
        self.path.write_bytes(self.frag)
        with self.assertRaises((ValueError,FileNotFoundError)):
            verify_binding(self.path,self.key)
