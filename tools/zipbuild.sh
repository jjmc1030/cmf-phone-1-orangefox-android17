#!/bin/bash
# Run as the build user after staging the pinned Tetris tree, including apex_fix.
set -eo pipefail
cd "${1:?staged tree required}"
if [ "$2" != "--from-rc1" ]; then
python3 - <<'PY'
import pathlib
root=pathlib.Path("bootable/recovery")
assert 'LOOP_CONFIGURE' in (root/'twrpApex.cpp').read_text()
changes={}
for name,count,ret in [('partition.cpp',3,'false'),('partitionmanager.cpp',4,'false'),('twrpinstall/twinstall.cpp',1,'INSTALL_ERROR')]:
    path=root/name
    s=path.read_text()
    guard='\tLOGERR("Tetris lab build: operation unavailable\\n");\n\treturn '+ret+';\n'
    if s.count(guard)!=count or s.count("Tetris lab build")!=count:
        raise SystemExit('expected staged lab tree: '+name)
    changes[path]=s.replace(guard,'')
for path,s in changes.items():
    path.write_text(s)
PY
python3 -B ../theme_fix.py bootable/recovery
fi
grep -q 'Tetris RC2: starting main UI' bootable/recovery/twrp.cpp
grep -q 'LOOP_CONFIGURE' bootable/recovery/twrpApex.cpp
if grep -q 'Tetris lab build' bootable/recovery/{partitionmanager.cpp,partition.cpp,twrpinstall/twinstall.cpp}; then exit 1; fi
export FOX_BUILD_DEVICE=Tetris BUILD_USERNAME=tetris BUILD_HOSTNAME=zipbuild
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LANG=C.UTF-8 LC_ALL=C.UTF-8 ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh
source device/nothing/Tetris/vendorsetup.sh
lunch twrp_Tetris-bp2a-eng
m -j6 vendorbootimage
python3 -B ../provenance.py "$PWD"
