# Building and inspecting RC2 revised

## Reproduce the installer

Use Linux, Go 1.23.4, Python 3.12 and the verified release ZIP. The packager accepts the original recovery.lz4 fragment or a ZIP containing it. It checks the recovery hash and compiles the updater from this repository. All commands below start at the repository root unless otherwise indicated.

```sh
cd installer
go vet .
python3 -B package_review.py /path/to/OrangeFox-R12-Tetris-InfinityX-4.3-RC2-revised.zip /tmp/rc2-rebuilt.zip
sha256sum /tmp/rc2-rebuilt.zip
```

Expected digest is `1920bef214aeb491929db07e914d42ebe6fade6064634a2e05c992c105ccbbbb`. The output file must be new. Use the tests in this directory with local fixtures described below.

## Build the recovery

Use a dedicated Linux filesystem with Android build dependencies, git, repo, lz4 and a local copy of the exact unmodified Project Infinity X 4.3 Tetris Vanilla 7 December 2026 full OTA. The tool checks ROM partition hashes. The recovery userspace is based on OrangeFox R12 fox_16.0, built for this Android 17 device profile. The upstream projects are pinned in [resolved.xml](tools/resolved.xml). The release snapshot contains text sources for bootable/recovery and vendor/recovery. Fetch upstream dependencies and binary resources using the manifest.

```bash
set -eo pipefail
SRC="$PWD/tools"
OTA=/absolute/path/to/Project_Infinity-X-4.3-Tetris-07.12.2026-VANILLA-UNOFFICIAL.zip
mkdir /path/to/new-build
cd /path/to/new-build
git clone https://github.com/jjmc1030/cmf-phone-1-evox11-kernel-recovery.git cmf
git -C cmf checkout --detach 42842fb72d9c04f155cda792a7cdf9eeedbcc512
python3 -B "$SRC/rom_inputs.py" "$OTA" inputs
cp "$SRC"/*.py "$SRC"/sources.json "$SRC"/resolved.xml .
mkdir fox
cd fox
repo init --depth=1 -u https://gitlab.com/OrangeFox/Manifest.git -b 57c0eb5f6bba9474940d4009cb54388af89ad716
python3 -B "$SRC/pin.py" "$PWD"
repo sync -c -j3 --no-clone-bundle
python3 -B "$SRC/stage.py" "$PWD"
python3 -B "$SRC/memory.py" "$PWD"
bash "$SRC/zipbuild.sh" "$PWD"
python3 -B "$SRC/tetris.py" fragment out/target/product/Tetris/vendor_boot.img ../recovery.lz4 --build-tree "$PWD"
export FOX_CORE="$PWD/bootable/recovery"
cd "$SRC"
python3 -B -m unittest discover
```

The preparation stage builds a restricted lab tree first. zipbuild.sh removes those lab guards and applies the RC2 theme change before compilation. The [patches](patches) are the corresponding checkout diffs for inspection. Do not apply them a second time. The checked-in [device tree](device/nothing/Tetris) is the staged tree. Do not flash the intermediate vendor_boot.img. Only the recovery fragment is used by the installer.

Rebuilding Android can change timestamps and hashes. A new payload requires its own independent review and image qualification. The released installer deliberately refuses a changed payload.

## Tests

The installer tests use local ROM inputs which are excluded from this repository. Set TETRIS_WORK to an absolute fixture directory containing live43/boot.img, test43/stock.img and test43/vbmeta.img from the matching ROM, bliss-check/stock.img and bliss-gapps/stock.img from Bliss Vanilla 231 and GApps 232, and ziprc2/{test43,bliss-check,bliss-gapps}.img from the corresponding offline repacks. The tests also use ../outputs/RC2-backup/vendor_boot_a-before-RC2.img and ../outputs/OrangeFox-Fix2/Fix2.lz4 relative to that directory. Never publish device backups. Run `go test -v ./...` inside installer. To run the simulated transaction and rollback test alone, use `go test -run '^TestTransaction$'`.
