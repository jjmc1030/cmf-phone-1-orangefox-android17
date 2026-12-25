import unittest,tempfile
from pathlib import Path
import tetris as t
from test_image import fixture

class Gates(unittest.TestCase):
    def test_unknown(self):
        with self.assertRaises(ValueError): t.release('0'*64)
    def test_slot(self):
        with self.assertRaises(ValueError): t.same({'slot':'a','serial':'x','product':'Tetris'},dict(slot='b',serial='x',product='Tetris'))
    def test_readback(self):
        with self.assertRaises(ValueError): t.match(b'wrong',t.digest(fixture()))
    def test_backup(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'original.img'
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError): t.checked(path,t.digest(fixture()))
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'original.img'
            t.save(path,b'first')
            with self.assertRaises(FileExistsError): t.save(path,b'second')
            self.assertEqual(path.read_bytes(),b'first')
    def test_ambiguous(self):
        with self.assertRaises(ValueError): t.variable('current-slot','current-slot: a\ncurrent-slot: b')
    def test_not_qualified(self):
        with self.assertRaises(ValueError): t.release(t.INFINITY)
