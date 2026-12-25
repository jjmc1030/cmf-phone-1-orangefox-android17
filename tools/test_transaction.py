import unittest, tempfile, json
import contextlib, io
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tetris as t

class Transaction(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.serial='abc'
        self.stock=b'original'
        self.candidate=b'candidate'
        self.meta=b'meta'
        self.state={'partition-size:vendor_boot_a':'0x4000000','unlocked':'yes','is-userspace':'no',
            'product':'Tetris','serialno':self.serial,'current-slot':'a','snapshot-update-status':'none',
            'version-bootloader':'fwa'}
        self.part=self.stock
        self.writes=[]
        self.policy={'candidate':t.digest(self.candidate),'vbmeta':t.digest(self.meta),'build':'TEST','bootloader':'fwa'}
        t.record(self.root/'report.json',{'source':{'sha256':t.digest(self.stock)}})
        t.save(self.root/'stock.img',self.stock)
        t.save(self.root/'candidate.lab',self.candidate)
        for p in [patch.dict(t.QUALIFIED,{t.digest(self.stock):self.policy}),patch('tetris.subprocess.run',self.device),
                  patch('builtins.input',side_effect=['INSTALL vendor_boot_a','RESTORE NO INTERVENING CHANGES vendor_boot_a'])]:
            p.start(); self.addCleanup(p.stop)
    def device(self,cmd,**kw):
        self.assertEqual(cmd[:3],['fastboot','-s','abc'])
        action,name=cmd[3:5]
        if action=='getvar': return SimpleNamespace(stdout=name+': '+self.state[name])
        if action=='fetch':
            Path(cmd[5]).write_bytes(self.meta if name=='vbmeta_a' else self.part)
        else:
            self.assertEqual((action,name),('flash','vendor_boot_a'))
            self.writes.append(Path(cmd[5]).read_bytes())
            self.part=self.writes[-1]
        return SimpleNamespace(stdout='OKAY')
    def run_tool(self,restore=False):
        with contextlib.redirect_stdout(io.StringIO()):
            t.operate(self.root,self.serial,restore)
    def test_restore(self):
        self.run_tool()
        self.run_tool(True)
        self.assertEqual(self.writes,[self.candidate,self.stock])
    def test_changed_during_restore(self):
        self.run_tool()
        def confirm(prompt):
            self.part=b'other firmware'
            return 'RESTORE NO INTERVENING CHANGES vendor_boot_a'
        with patch('builtins.input',confirm), self.assertRaises(ValueError):
            self.run_tool(True)
        self.assertEqual(self.writes,[self.candidate])
    def test_lost_backup(self):
        def confirm(prompt):
            (self.root/'readback.img').write_bytes(b'damaged')
            return 'INSTALL vendor_boot_a'
        with patch('builtins.input',confirm), self.assertRaises(ValueError):
            self.run_tool()
        self.assertFalse(self.writes)
    def test_wrong_build(self):
        self.run_tool()
        self.policy['build']='Other'
        with self.assertRaises(ValueError): self.run_tool(True)
        self.assertEqual(self.writes,[self.candidate])
    def test_wrong_firmware(self):
        self.state['version-bootloader']='fwb'
        with self.assertRaises(ValueError): self.run_tool()
        self.assertFalse(self.writes)
    def test_stale_after_install(self):
        self.run_tool()
        self.part=b'new OTA'
        with self.assertRaises(ValueError): self.run_tool(True)
        self.assertEqual(self.writes,[self.candidate])
    def test_ota_pending(self):
        self.state['snapshot-update-status']='merging'
        with self.assertRaises(ValueError): self.run_tool()
        self.assertFalse(self.writes)
    def test_interrupted(self):
        original=self.device
        def fail(cmd,**kw):
            if cmd[3]=='flash': raise OSError('unplugged')
            return original(cmd,**kw)
        with patch('tetris.subprocess.run',fail):
            with self.assertRaises(OSError): self.run_tool()
        self.assertTrue((self.root/'pending.json').exists())
        self.assertEqual((self.root/'readback.img').read_bytes(),self.stock)
        self.assertFalse((self.root/'written.json').exists())
