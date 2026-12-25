"""Exercise the compiled recovery loop function with real files and fake block devices."""
import os, subprocess, tempfile, unittest
from pathlib import Path

class Apex(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("FOX_CORE"), "requires a Linux recovery checkout")
    def test_loop_config(self):
        src=(Path(os.environ['FOX_CORE'])/'twrpApex.cpp').read_text()
        body=src[src.index('bool twrpApex::loadApexImage('):src.index('bool twrpApex::Unmount()')]
        fixture=Path(__file__).with_name('loop_fixture.cpp').read_text()
        with tempfile.TemporaryDirectory() as t:
            cpp=Path(t)/'test.cpp'
            cpp.write_text(fixture.replace('// FUNCTION',body))
            subprocess.run(['g++','-std=c++17',str(cpp),'-o',t+'/test'],check=True)
            data=Path(t)/'shim.apex'
            data.write_bytes(bytes(274432))
            subprocess.run([t+'/test',os.environ.get('FOX_PAYLOAD',str(data))],check=True)
