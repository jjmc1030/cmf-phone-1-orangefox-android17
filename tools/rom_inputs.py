"""Prepare local Tetris build inputs on Linux. No archive paths are extracted."""
import sys, subprocess, struct, re
from pathlib import Path
from image import read, parse, check, digest, codec
from ota import load
from tetris import INFINITY, match

SETS={INFINITY:dict(
    boot='c03d37d1c0769b2bb6de7ca6fe04c8f9c8bb2be9d76a16496d8a3e9045ce5e20',
    dtbo='5ac430799f440affc6031f643fe27143f4b14581e6c433929b1a6d9446887f06',
    vbmeta='0e7c60ea0ebe64346496bb449fcec215d1bdfb957144e8ef46d9bec691feeae4')}

def files(b):
    p=0
    while p<len(b):
        check(p+110<=len(b) and b[p:p+6] in (b'070701',b'070702'),'expected newc')
        fields=[int(b[p+i:p+i+8],16) for i in range(6,110,8)]
        p+=110
        n=fields[11]; size=fields[6]
        check(1<=n<=4096 and b[p+n-1:p+n]==b'\0','invalid cpio path')
        name=b[p:p+n-1].decode().removeprefix('./')
        p=(p+n+3)&~3
        check(p+size<=len(b),'short cpio')
        if name=='TRAILER!!!': return
        if fields[1]&0o170000==0o100000:
            yield name,b[p:p+size]
        p=(p+size+3)&~3
    raise ValueError('missing trailer')

def decompress(data):
    check(codec(data)=='lz4-legacy','need legacy LZ4')
    import tempfile
    with tempfile.TemporaryFile() as f:
        f.write(data); f.seek(0)
        with subprocess.Popen(['lz4','-dc'],stdin=f,stdout=subprocess.PIPE) as proc:
            raw=proc.stdout.read(256*1024**2+1)
            if len(raw)>256*1024**2:
                proc.kill()
                raise ValueError('oversized ramdisk')
            check(proc.wait()==0,'lz4 failure')
    return raw

def unpack(data):
    return dict(files(decompress(data)))

def extract(folder,out):
    data=load(folder)
    check(digest(data) in SETS,'no complete, reviewed image set for build')
    expected=SETS[digest(data)]
    match(load(folder,'vbmeta'),expected['vbmeta'])
    img=parse(data)
    check(len(img.ids)==2 and img.index==1 and b'/Tetris:17/' in data[img.end:],'need Android 17 Tetris fingerprint and two fragments')
    platform=unpack(img.parts[0]); recovery=unpack(img.parts[1])
    check('system/bin/hw/android.hardware.boot-service.default_recovery' in recovery,'unsupported boot service')
    boot=match(load(folder,'boot'),expected['boot'])
    n=struct.unpack_from('<I',boot,8)[0]
    check(boot[:8]==b'ANDROID!' and struct.unpack_from('<I',boot,40)[0]==4 and 0<n<=len(boot)-4096,'boot header')
    dtbo=match(load(folder,'dtbo'),expected['dtbo'])
    check(dtbo.startswith(bytes.fromhex('d7b7ab1e')),'dtbo')
    k=out/'Tetris-kernel'
    k.mkdir(parents=True)
    (k/'Image').write_bytes(boot[4096:4096+n])
    (k/'dtbo.img').write_bytes(dtbo)
    (k/'dtbs').mkdir()
    (k/'dtbs/mt6878.dtb').write_bytes(img.dtb)
    m=k/'vendor_boot'; m.mkdir()
    for name,b in platform.items():
        if re.fullmatch(r'lib/modules/[\w.+-]+\.ko',name):
            (m/Path(name).name).write_bytes(b)
    for name in ['modules.load','modules.load.recovery']:
        names=[]
        for line in platform['lib/modules/'+name].decode().splitlines():
            stem=Path(line.strip()).name.removesuffix('.ko')
            if not stem: continue
            matches=[p.name for p in m.glob('*.ko') if p.stem.replace('-','_')==stem.replace('-','_')]
            check(len(matches)==1,'module missing or ambiguous: '+stem)
            names.append(matches[0])
        (m/name).write_text('\n'.join(names)+'\n')
    (out/'recovery.fstab').write_bytes(recovery['system/etc/recovery.fstab'])
    (out/'vendor_boot.sha256').write_text(digest(data)+'\n')
    print('AIDL boot control found. Modules:',len(list(m.glob('*.ko'))),digest(data))

if __name__=='__main__':
    extract(Path(sys.argv[1]),Path(sys.argv[2]))
