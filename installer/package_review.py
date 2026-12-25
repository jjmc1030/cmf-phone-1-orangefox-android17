"""Repackage the locally verified RC2 ramdisk with the unpublished installer."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo
from tempfile import TemporaryDirectory
import os,subprocess,sys

def require(ok):
    if not ok:
        raise ValueError("Unexpected build input or output")

src=Path(sys.argv[1])
out=Path(sys.argv[2])
if src.suffix==".lz4":
    fox=src.read_bytes()
else:
    with ZipFile(src) as z:
        fox=z.read("recovery.lz4")
pin=sha256(fox).hexdigest()
require(pin=="d57e13fd7875aa30767984d61b4f93a5ef886bc08f315bf17bd54dd159ee8dde")
env=dict(os.environ,GO111MODULE="on",GOWORK="off",GOPROXY="off",CGO_ENABLED="0",GOOS="linux",GOARCH="arm64",GOTOOLCHAIN="local")
with TemporaryDirectory() as t:
    updater=Path(t)/"update-binary"
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-ldflags",f"-s -w -X main.payloadHash={pin}","-o",str(updater),"."],env=env,check=True)
    data=updater.read_bytes()
    require(data[18:20]==b"\xb7\x00" and b"/mnt/c/" not in data and b"/Users/" not in data and pin.encode() in data)
    prefix="META-INF/com/google/android/"
    with ZipFile(out,"x") as z:
        z.writestr(ZipInfo(prefix+"update-binary"),data)
        z.writestr(ZipInfo(prefix+"updater-script"),b"# Tetris Infinity X 4.3 installer review\n")
        z.writestr(ZipInfo("recovery.lz4"),fox)
with ZipFile(out) as z:
    require(z.testzip() is None and z.read("recovery.lz4")==fox)
print(sha256(out.read_bytes()).hexdigest())
