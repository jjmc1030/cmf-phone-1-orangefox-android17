#!/usr/bin/env bash
# Use an isolated repo tree on a native Linux filesystem.
set -eo pipefail
scripts="$(cd "$(dirname "$0")" && pwd)"
cd "${1:?path to staged OrangeFox checkout}"
test -f device/nothing/Tetris/BoardConfig.mk
test -f device/nothing/Tetris-kernel/Image
grep -q 'Tetris lab build' bootable/recovery/partitionmanager.cpp
export FOX_BUILD_DEVICE=Tetris
export BUILD_USERNAME=tetris
export BUILD_HOSTNAME=lab
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh
source device/nothing/Tetris/vendorsetup.sh
lunch twrp_Tetris-bp2a-eng
m -j"${JOBS:-4}" vendorbootimage
test -s out/target/product/Tetris/vendor_boot.img
python3 -B "$scripts/provenance.py" "$PWD"
echo 'Lab build complete. Do not flash the build-tree vendor_boot. Extract its recovery fragment only.'
