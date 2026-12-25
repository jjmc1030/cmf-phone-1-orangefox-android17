import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from misc_label import install, verify

class MiscLabel(unittest.TestCase):
    def test_permanent(self):
        with TemporaryDirectory() as d:
            target = Path(d)
            (target/'BoardConfig.mk').write_text('DEVICE_PATH := device/nothing/Tetris\n')
            install(target)
            install(target)
            self.assertEqual((target/'BoardConfig.mk').read_text().count('BOARD_VENDOR_SEPOLICY_DIRS'), 1)
            data=(target/'sepolicy/file_contexts').read_bytes()
            self.assertEqual(data.split(),[b'/dev/block/by-name/misc',b'u:object_r:misc_block_device:s0'])
            verify({'vendor_file_contexts':data})
    def test_missing_or_wrong(self):
        for line in [b'',b'/dev/block/by-name/misc2 u:object_r:misc_block_device:s0',
                     b'/dev/block/by-name/misc u:object_r:block_device:s0']:
            with self.assertRaises(ValueError): verify({'vendor_file_contexts':line})
