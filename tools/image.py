"""Strict CMF v4 vendor_boot layout. Never reuse a stale AVB footer."""
import struct, hashlib
from dataclasses import dataclass
from pathlib import Path

MAX=67108864
def check(ok,why):
    if not ok: raise ValueError(why)

def digest(b): return hashlib.sha256(b).hexdigest()

def read(path):
    with Path(path).open('rb') as f:
        b=f.read(MAX+1)
    check(0<len(b)<=MAX,'file outside size limit')
    return b

def codec(b):
    for magic,name in [(b'\x02\x21\x4c\x18','lz4-legacy'),(b'\x04\x22\x4d\x18','lz4'),(b'\x1f\x8b','gzip')]:
        if not b.startswith(magic): continue
        check(len(b)>=18,'short recovery stream')
        if name=='lz4-legacy':
            offset=4
            while offset<len(b):
                check(offset+4<=len(b),'partial LZ4 size')
                n=struct.unpack_from('<I',b,offset)[0]
                offset+=4
                check(0<n<=8421520 and offset+n<=len(b),'invalid LZ4 block')
                offset+=n
        return name
    raise ValueError('unsupported recovery compression')

@dataclass
class Image:
    header: bytes
    parts: list
    ids: list
    dtb: bytes
    config: bytes
    index: int
    end: int
    avb: bool

    def describe(self):
        return dict(version=4,page=4096,footer=self.avb,body_bytes=self.end,
            compression=codec(self.parts[self.index]),dtb=digest(self.dtb),bootconfig=digest(self.config),
            fragments=[dict(type=int.from_bytes(key[:4],'little'),name=key[4:36].rstrip(b'\0').decode('ascii'),
                        size=len(b),sha256=digest(b),identity=digest(key)) for key,b in zip(self.ids,self.parts)])

def parse(data):
    check(4096<=len(data)<=MAX,'image size')
    magic,v,page=struct.unpack_from('<8sII',data)
    check((magic,v,page)==(b'VNDRBOOT',4,4096),'expected Tetris v4/4096')
    n=struct.unpack_from('<I',data,24)[0]
    h,d,_,t,count,width,c=struct.unpack_from('<IIQ4I',data,2096)
    check(h==2128 and d and 2<=count<=64 and width==108 and t==count*width,'unsupported header/table')
    pos=4096
    def section(size):
        nonlocal pos
        start=pos
        pos+=(size+4095)//4096*4096
        check(pos<=len(data) and not any(data[start+size:pos]),'truncated or nonzero padding')
        return data[start:start+size]
    blob,dtb,table,config=map(section,[n,d,t,c])
    parts=[]; ids=[]; names=set(); recovery=[]; offset=0
    for i in range(count):
        row=table[i*108:(i+1)*108]
        size,off,kind=struct.unpack_from('<III',row)
        name=row[12:44].rstrip(b'\0')
        check(kind in (0,1,2,3) and name not in names and b'\0' not in name,'ambiguous table')
        names.add(name)
        check(size and off==offset and off+size<=n,'fragment gap or overlap')
        offset+=size
        if kind==2: recovery.append(i)
        parts.append(blob[off:offset]); ids.append(row[8:])
    check(offset==n and len(recovery)==1 and any(k[:4]==b'\x01\0\0\0' for k in ids),'need platform and one recovery')
    avb=data[-64:-60]==b'AVBf'
    if avb:
        major,minor,original,at,size=struct.unpack_from('>IIQQQ',data,len(data)-60)
        check(major==1 and minor==0 and original==pos and at>=pos and size>=256 and at+size<=len(data)-64
              and data[at:at+4]==b'AVB0','invalid AVB layout')
    else:
        check(not any(data[pos:]),'unknown image trailer')
    return Image(data[:4096],parts,ids,dtb,config,recovery[0],pos,avb)

def body(img,fragment,limit=MAX):
    check(codec(fragment)==codec(img.parts[img.index]),'compression mismatch')
    parts=img.parts.copy()
    parts[img.index]=fragment
    header=bytearray(img.header)
    table=bytearray()
    offset=0
    for part,key in zip(parts,img.ids):
        table.extend(struct.pack('<II',len(part),offset)+key)
        offset+=len(part)
    struct.pack_into('<I',header,24,offset)
    out=bytes(header)
    for b in [b''.join(parts),img.dtb,bytes(table),img.config]:
        out+=b+bytes(-len(b)%4096)
    check(len(out)<=min(MAX,limit),'partition overflow')
    built=parse(out)
    check((built.parts,built.ids,built.dtb,built.config)==(parts,img.ids,img.dtb,img.config),'preservation failure')
    return out

def replace(data,fragment,limit=MAX):
    img=parse(data)
    check(not img.avb,'AVB requires a separately verified final image')
    return body(img,fragment,limit)
