"""Independent Linux-only offline test. No device access."""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path
from image import check, digest, parse, read
from tetris import prepare, report, LAB
import ota

ROOT=Path(__file__).resolve().parent
def unpack(folder,data):
    path=folder.with_suffix('.img')
    path.write_bytes(data)
    subprocess.run([sys.executable,str(ROOT/'third_party/unpack_bootimg.py'),
                    '--boot_img',str(path),'--out',str(folder)],check=True,stdout=subprocess.DEVNULL)

def test(source,custom=None):
    raw=ota.load(source)
    h=digest(raw)
    check(h in LAB,'unknown image')
    tool=ROOT/'third_party/avbtool.py'
    img=parse(raw)
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        base=tmp/'base'
        unpack(base,raw)
        orig=(base/'vendor_ramdisk01').read_bytes()
        check(orig==img.parts[img.index],'recovery selection mismatch')
        prepare(raw,orig,tmp/'exact',tool)
        same=read(tmp/'exact/candidate.lab')
        check(same==raw,'original image could not be reproduced')
        if custom:
            from binding import verify_binding
            fragment=verify_binding(custom,h)
            from provenance import validate
            validate(fragment)
            label='local lab build'
        else:
            # Local, allowlisted inputs only. Exercise table movement without booting.
            archive=subprocess.check_output(['lz4','-dc',str(base/'vendor_ramdisk01')])
            fragment=subprocess.check_output(['lz4','-l','-1','-c'],input=archive)
            check(len(fragment)!=len(orig),'need changed size')
            check(subprocess.check_output(['lz4','-dc'],input=fragment)==archive,'recompression mismatch')
            label='same stock recovery, different LZ4 compression'
        prepare(raw,fragment,tmp/'new',tool)
        new=read(tmp/'new/candidate.lab')
        changed=tmp/'changed'
        unpack(changed,new)
        for name in ('vendor_ramdisk00','dtb','bootconfig'):
            check((base/name).read_bytes()==(changed/name).read_bytes(),'changed '+name)
        check((changed/'vendor_ramdisk01').read_bytes()==fragment,'wrong replacement')
        return dict(source=report(raw),exact_roundtrip=True,experiment=label,
                    platform_dtb_bootconfig_identical=True,extracted_recovery_matches=True,
                    replacement_bytes=len(fragment),result_sha256=digest(new),hardware_tested=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('report',type=Path)
    p.add_argument('--fragment',type=Path)
    a=p.parse_args()
    info=test(a.source,a.fragment)
    with a.report.open('x') as f: json.dump(info,f,indent=2)
