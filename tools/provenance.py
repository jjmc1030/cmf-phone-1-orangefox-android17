"""Local lab reproducibility and content checks."""
from pathlib import Path
import json, subprocess, sys, xml.etree.ElementTree as ET
from image import digest, check, read, parse

ROOT=Path(__file__).resolve().parent
INPUTS='c82e7e44b43663f1cd798c49a1484167553eb381a1728904eb2e3ad48bb41ec1'

def inventory(path):
    rows=[]
    for f in sorted(path.rglob('*'),key=lambda p:p.relative_to(path).as_posix()):
        check(not f.is_symlink(),'linked input')
        if f.is_file():
            rows.append(digest(read(f))+'  ./'+f.relative_to(path).as_posix()+'\n')
    return digest(''.join(rows).encode())

def reviewed(key):
    from rom_inputs import SETS
    check(key in SETS,'no verified input set for this stock key')

def compare(expected,current):
    check(expected and expected==current,'resolved Android project revisions differ')

def projects(xml):
    ids={}
    for node in ET.fromstring(xml).iter('project'):
        name=node.get('path',node.get('name'))
        check(name not in ids,'duplicate source project')
        ids[name]=node.attrib['revision']
    return ids

def lock(tree):
    expected=projects((ROOT/'resolved.xml').read_bytes())
    actual=projects(subprocess.check_output(['repo','manifest','-r'],cwd=tree))
    compare(expected,actual)

def manifests(files):
    for path,raw in files.items():
        for area,kind in [('system','framework'),('vendor','device')]:
            if path.startswith(area+'/etc/vintf/manifest') and path.endswith('.xml'):
                check(ET.fromstring(raw).get('type')==kind,'expected '+kind+' manifest at '+path)
    check(b'IBootControl/default' in files.get('vendor/etc/vintf/manifest.xml',b''),'missing vendor boot control')

def essential(files):
    from misc_label import verify
    verify(files)
    manifests(files)
    for name in ('system/bin/recovery','system/bin/fastbootd','system/bin/hw/android.hardware.boot-service.default_recovery'):
        binary=files.get(name,b'')
        check(binary.startswith(b'\x7fELF\x02\x01') and binary[18:20]==b'\xb7\0','missing arm64 '+name)
    fstab=files.get('system/etc/recovery.fstab',b'')
    check(b'/metadata' in fstab and b'/data' in fstab,'missing recovery fstab')
    check(any(n.endswith('twrp_trustonic_setup.sh') for n in files),'Trustonic setup missing')
    check(any('twres/' in n for n in files),'recovery resources missing')
    for name in ('minadbd','keystore2','update_engine_sideload'):
        check('system/bin/'+name in files,'missing '+name)

def validate(fragment):
    from rom_inputs import unpack
    essential(unpack(fragment))

def check_seal(seal,key,data):
    reviewed(key)
    check(seal==dict(stock=key,image=digest(data),inputs=INPUTS),'stale build output')

def seal(tree):
    key=(tree/'device/nothing/Tetris/stock.sha256').read_text().strip()
    reviewed(key)
    check(inventory(tree.parent/'inputs')==INPUTS,'changed ROM input set')
    check(inventory(tree/'device/nothing/Tetris-kernel')==inventory(tree.parent/'inputs/Tetris-kernel'),'changed staged kernel or modules')
    path=tree/'out/target/product/Tetris/vendor_boot.img'
    data=read(path)
    img=parse(data)
    validate(img.parts[img.index])
    result=dict(stock=key,image=digest(data),inputs=INPUTS)
    path.with_suffix('.lab.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__': seal(Path(sys.argv[1]).resolve())
