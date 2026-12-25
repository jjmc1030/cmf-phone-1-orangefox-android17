"""Read requested boot partitions from a full A/B OTA."""
import bz2, lzma, struct, zipfile, hashlib
from image import MAX,check

def fields(buf):
    check(isinstance(buf,bytes),'expected bytes')
    p=0
    def number():
        nonlocal p
        n=0
        for i in range(10):
            check(p<len(buf),'short varint')
            b=buf[p]; p+=1
            n|=(b&127)<<(7*i)
            if b<128: return n
        raise ValueError('varint overflow')
    out={}
    for _ in range(100000):
        if p==len(buf): return out
        tag,wire=divmod(number(),8)
        check(tag and wire in (0,1,2,5),'unknown wire type')
        if wire==0: value=number()
        else:
            size=number() if wire==2 else (8 if wire==1 else 4)
            check(size<=len(buf)-p,'short message')
            value=buf[p:p+size]; p+=size
        out.setdefault(tag,[]).append(value)
    raise ValueError('oversized message')

def one(d,n,default=None):
    values=d.get(n,[default])
    check(len(values)==1 and values[0]!=None,'missing or duplicate field')
    return values[0]

def partition(manifest,name='vendor_boot'):
    m=fields(manifest)
    check(one(m,12,0)==0,'incremental OTA')
    check(one(m,3,4096)==4096,'block size')
    targets=[]
    for b in m.get(13,[]):
        p=fields(b)
        check(6 not in p,'incremental partition')
        if one(p,1)==name.encode('ascii'): targets.append(p)
    check(len(targets)==1,name+' missing or duplicated')
    return targets[0]

def payload(f,name='vendor_boot'):
    hdr=f.read(24)
    check(len(hdr)==24,'short payload')
    magic,version,n,sig=struct.unpack('>4sQQI',hdr)
    check(magic==b'CrAU' and version==2 and n<=16*1024**2 and sig<=65536,'payload format')
    p=partition(f.read(n),name)
    start=24+n+sig
    info=fields(one(p,7))
    size=one(info,1)
    check(0<size<=MAX and size%4096==0,'invalid size')
    result=bytearray(size)
    seen=set()
    total=0
    for entry in p.get(8,[]):
        op=fields(entry)
        kind=one(op,1)
        check(kind in (0,1,6,8) and 4 not in op,'unsupported operation')
        ranges=[]
        count=0
        for ext in op.get(6,[]):
            e=fields(ext)
            a,k=one(e,1),one(e,2)
            check(k and a+k<=size//4096,'invalid extent')
            for j in range(a,a+k):
                check(j not in seen,'overlap')
                seen.add(j)
            ranges.append((a*4096,k*4096)); count+=k*4096
        check(count,'no extents')
        if kind==6: continue
        length=one(op,3)
        total+=length
        offset=one(op,2,0)
        check(length and total<=MAX*2 and offset<12*1024**3,'operation size')
        f.seek(start+offset)
        data=f.read(length)
        check(len(data)==length and hashlib.sha256(data).digest()==one(op,8),'bad operation hash')
        if kind in (1,8):
            decoder=bz2.BZ2Decompressor() if kind==1 else lzma.LZMADecompressor(memlimit=128*1024**2)
            data=decoder.decompress(data,max_length=count+1)
            check(decoder.eof and not decoder.unused_data,'invalid compressed stream')
        check(len(data)==count,'operation length mismatch')
        i=0
        for a,k in ranges:
            result[a:a+k]=data[i:i+k]; i+=k
    check(len(seen)*4096==size and hashlib.sha256(result).digest()==one(info,2),'incomplete or corrupt payload')
    return bytes(result)

def load(path,name='vendor_boot'):
    from image import read
    check(name in ('vendor_boot','boot','dtbo','vbmeta'),'unsupported partition')
    if path.is_dir(): path=path/(name+'.img')
    if path.suffix.lower()=='.bin':
        with path.open('rb') as f: return payload(f,name)
    if path.suffix.lower()!='.zip': return read(path)
    with zipfile.ZipFile(path) as z:
        entries=[e for e in z.infolist() if e.filename in (name+'.img','payload.bin')]
        check(len(entries)==1,'ambiguous OTA')
        e=entries[0]
        with z.open(e) as f:
            if e.filename=='payload.bin':
                check(e.compress_type==0 and e.file_size<=12*1024**3,'require stored payload')
                return payload(f,name)
            check(e.file_size<=MAX,'oversized image')
            return f.read(MAX+1)
