import unittest, tempfile
from pathlib import Path
import stage

class Source(unittest.TestCase):
    def test_aidl_vendor_only(self):
        rule='    vintf_fragment_modules: ["android.hardware.boot-service.default.xml.recovery"],\n'
        self.assertEqual(stage.aidl('boot\n'+rule+'service\n'),'boot\nservice\n')
    def test_missing_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                stage.inputs(Path(d))
    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                stage.verify(Path(d), "0"*40)
    def test_drift(self):
        with self.assertRaises(ValueError):
            stage.edit("different", "old", "new")
