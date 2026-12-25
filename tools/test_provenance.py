from pathlib import Path
import unittest, tempfile
import provenance as p
from image import digest, codec
from tetris import INFINITY, LAB

class Checks(unittest.TestCase):
    def test_wrong_vintf(self):
        with self.assertRaisesRegex(ValueError,'framework'):
            p.manifests({'system/etc/vintf/manifest/bad.xml':b'<manifest type="device"/>'})
    def test_manifest_drift(self):
        with self.assertRaises(ValueError):
            p.compare({'hardware/interfaces':'a'}, {'hardware/interfaces':'b'})
    def test_unreviewed_stock(self):
        with self.assertRaises(ValueError):
            p.reviewed(next(k for k in LAB if k!=INFINITY))
    def test_modified_module(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'driver.ko'
            f.write_bytes(b'a')
            original=p.inventory(f.parent)
            f.write_bytes(b'b')
            self.assertNotEqual(p.inventory(f.parent),original)
    def test_stale_build(self):
        with self.assertRaises(ValueError):
            p.check_seal({'stock':INFINITY,'image':digest(b'old')},INFINITY,b'new')
    def test_truncated(self):
        for header in [b'\x1f\x8b',bytes.fromhex('02214c18'),bytes.fromhex('02214c1800040000')+b'abc']:
            with self.assertRaises(ValueError): codec(header)
    def test_missing_executable(self):
        with self.assertRaises(ValueError): p.essential({'system/etc/recovery.fstab':b'data'})
    def test_bad_archive(self):
        from rom_inputs import files
        with self.assertRaises(ValueError): list(files(b'070701'))
