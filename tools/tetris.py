"""CMF Phone 1 recovery lab utility. No supported hardware releases yet."""
import argparse, json, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
from image import body, parse, check, digest, read, MAX
import ota
from binding import bind, verify_binding

INFINITY='a679fa3cf2bc84d266cc5374ca9da8bc3b8e12d6c0344157536022fca49def67'
FINGERPRINT='Nothing/infinity_Tetris/Tetris:17/CP2A.260605.016/eng.androi:user/release-keys'
SALT='caa99ee3323d943b1adcb3a83192117a402c7c879213d0599dae753f77a42f25'
BLISS_SALT='a90e7582fa6c1053f5c174b19d7f3d31dca82d4957ad9d9b28449f8135c2a8e9'
LAB={
    INFINITY:(FINGERPRINT,SALT),
    '0ce0341dbd54cef9bd5693a0b0a8dd6062a3431af72ea94f2a7e90beb79c95ff':
        ('Nothing/bliss_Tetris/Tetris:17/CP2A.260605.016/231:userdebug/release-keys',BLISS_SALT),
    '7aa1d01b0abf7c4ac3890915edf061fe329f49b3eddcaec87b074875d85c9e5a':
        ('Nothing/bliss_Tetris/Tetris:17/CP2A.260605.016/232:userdebug/release-keys',BLISS_SALT)}
# Only reviewed source releases may add exact input, output and vbmeta digests.
QUALIFIED={}

def release(key):
    check(key in QUALIFIED,'No hardware-qualified release for this build. No write permitted.')
    return QUALIFIED[key]

def report(b):
    h=digest(b)
    return dict(sha256=h,bytes=len(b),qualified=h in QUALIFIED,
        fingerprint=LAB[h][0] if h in LAB else 'unrecognized',**parse(b).describe())

def save(path,data):
    with path.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())

def record(path,obj):
    save(path,(json.dumps(obj,indent=2)+'\n').encode())

def match(data,expected):
    check(digest(data)==expected,'SHA-256 mismatch')
    return data

def checked(path,expected): return match(read(path),expected)

def prepare(raw,fragment,out,tool):
    check(digest(raw) in LAB,'unknown build, inspection only')
    fingerprint,salt=LAB[digest(raw)]
    checked(tool,'1aa6f2b462aa67aa3fdf488bee83ab517de8ad9d8228c7b45c35267ab2cf6781')
    img=parse(raw)
    check(img.avb and len(raw)==MAX,'unexpected footer policy')
    if fragment!=img.parts[img.index]:
        from rom_inputs import decompress,files
        from provenance import essential
        unpacked=decompress(fragment)
        if unpacked!=decompress(img.parts[img.index]):
            essential(dict(files(unpacked)))
    rebuilt=body(img,fragment,MAX-69632)
    def avb(*args):
        subprocess.run([sys.executable,str(tool.resolve()),*args],check=True)
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'vendor_boot.img'
        p.write_bytes(raw)
        avb('verify_image','--image',str(p))
        p.write_bytes(rebuilt)
        # These allowlisted stock profiles use a local unsigned hash footer.
        avb('add_hash_footer','--image',str(p),'--partition_size',str(MAX),
            '--partition_name','vendor_boot','--algorithm','NONE','--hash_algorithm','sha256',
            '--salt',salt,'--prop','com.android.build.vendor_boot.fingerprint:'+fingerprint)
        avb('verify_image','--image',str(p))
        result=read(p)
    after=parse(result)
    check(after.avb and len(result)==MAX and result[:after.end]==rebuilt,'footer verification failed')
    if fragment==img.parts[img.index]:
        check(raw==result,'non-identical no-op repack')
    out.mkdir(parents=True,exist_ok=False)
    save(out/'stock.img',raw)
    save(out/'candidate.lab',result)
    record(out/'report.json',dict(source=report(raw),candidate=report(result),
        status='Offline lab only. External vbmeta trust and phone behavior unverified.'))
    print('Saved offline comparison in',out)

def variable(key,text):
    vals=re.findall(r'(?m)^(?:\(bootloader\)\s*)?'+re.escape(key)+r':\s*([^\s]+)\s*$',text)
    check(len(vals)==1,'missing or ambiguous '+key)
    return vals[0]

def same(old,new):
    for k in ('product','serial','slot'):
        check(old[k]==new[k],'changed '+k)

def operate(folder,serial,restore):
    r=json.loads((folder/'report.json').read_text())
    src=r['source']['sha256']
    policy=release(src)
    check(re.fullmatch('[a-zA-Z0-9_.-]+',serial),'bad serial')
    stock=checked(folder/'stock.img',src)
    def fb(*args):
        return subprocess.run(['fastboot','-s',serial,*args],stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,text=True,check=True,timeout=180).stdout
    def var(key): return variable(key,fb('getvar',key))
    def state():
        check(var('unlocked')=='yes' and var('is-userspace')=='no','need unlocked bootloader fastboot')
        check(var('snapshot-update-status')=='none','OTA state not clear')
        check(var('version-bootloader')==policy['bootloader'],'firmware mismatch')
        dev=dict(product=var('product'),serial=var('serialno'),slot=var('current-slot'))
        check(dev['product'].lower()=='tetris' and dev['serial']==serial and dev['slot'] in ('a','b'),'device mismatch')
        return dev
    dev=state()
    slot=dev['slot']
    part='vendor_boot_'+slot
    check(int(var('partition-size:'+part),0)==MAX,'partition size mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        def fetch(name,expected=None):
            dest=Path(tmp)/(name+str(len(list(Path(tmp).iterdir()))))
            fb('fetch',name,str(dest))
            return checked(dest,expected) if expected else read(dest)
        fetch('vbmeta_'+slot,policy['vbmeta'])
        log=folder/'pending.json'
        check(not (folder/'restored.json').exists(),'closed transaction')
        if restore:
            prior=json.loads(log.read_text())
            same(prior,dev)
            check(prior['original']==src and prior['target']==policy['candidate'] and
                  prior['build']==policy['build'],'transaction mismatch')
            data=checked(folder/'readback.img',src)
            observed=digest(fetch(part,policy['candidate'] if (folder/'written.json').exists() else None))
            phrase='RESTORE NO INTERVENING CHANGES '+part
        else:
            data=checked(folder/'candidate.lab',policy['candidate'])
            check(not log.exists(),'existing transaction')
            save(folder/'readback.img',fetch(part,src))
            phrase='INSTALL '+part
        check(input(f'{serial} {policy["build"]}. Type {phrase} to continue: ')==phrase,'cancelled')
        same(dev,state())
        fetch('vbmeta_'+slot,policy['vbmeta'])
        if restore:
            fetch(part,observed)
        else:
            fetch(part,src)
            checked(folder/'readback.img',src)
            record(log,dict(**dev,original=src,target=digest(data),build=policy['build']))
        path=Path(tmp)/'verified.img'
        save(path,data)
        fb('flash',part,str(path))
        record(folder/('restored.json' if restore else 'written.json'),dict(**dev,sha256=digest(data)))
        print('Fastboot write completed. Boot validation remains required.')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='cmd',required=True)
    for cmd in ('inspect','fragment','prepare','install','restore'):
        p=sub.add_parser(cmd)
        p.add_argument('path',type=Path)
        if cmd=='fragment':
            p.add_argument('out',type=Path)
            p.add_argument('--build-tree',type=Path,help='only for the staged Linux build output')
        if cmd=='prepare':
            p.add_argument('fragment',type=Path); p.add_argument('out',type=Path)
            p.add_argument('--avbtool',type=Path,default=Path(__file__).resolve().parent/'third_party/avbtool.py',help='trusted AOSP avbtool.py')
        if cmd in ('install','restore'): p.add_argument('--serial',required=True)
    a=parser.parse_args()
    if a.cmd in ('install','restore'): return operate(a.path,a.serial,a.cmd=='restore')
    data=ota.load(a.path)
    if a.cmd=='inspect': print(json.dumps(report(data),indent=2))
    elif a.cmd=='fragment':
        img=parse(data)
        key=digest(data)
        if a.build_tree:
            expected=a.build_tree/'out/target/product/Tetris/vendor_boot.img'
            check(expected.resolve()==a.path.resolve(),'unexpected build output path')
            key=(a.build_tree/'device/nothing/Tetris/stock.sha256').read_text().strip()
            from provenance import check_seal
            check_seal(json.loads(expected.with_suffix('.lab.json').read_text()),key,data)
        bind(a.out,key,img.parts[img.index])
    else: prepare(data,verify_binding(a.fragment,digest(data)),a.out,a.avbtool)

if __name__=='__main__':
    try: main()
    except (ValueError,TypeError,KeyError,OSError,EOFError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        sys.exit('Stopped: '+str(e))
