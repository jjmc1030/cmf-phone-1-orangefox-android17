"""Use the Infinity X by-name mapping for the boot control HAL in recovery."""
from pathlib import Path
import sys

RULE='/dev/block/by-name/misc u:object_r:misc_block_device:s0'
CONFIG='BOARD_VENDOR_SEPOLICY_DIRS += device/nothing/Tetris/sepolicy'

def install(target):
    board=target/'BoardConfig.mk'
    config=board.read_text()
    if 'DEVICE_PATH := device/nothing/Tetris' not in config:
        raise ValueError('Unexpected board')
    rules=target/'sepolicy/file_contexts'
    rules.parent.mkdir(exist_ok=True)
    if not rules.exists():
        with rules.open('x') as f: f.write(RULE+'\n')
    verify({'vendor_file_contexts':rules.read_bytes()})
    if CONFIG not in config.splitlines():
        with board.open('a') as f: f.write('\n'+CONFIG+'\n')

def verify(files):
    rows=[line.split() for line in files.get('vendor_file_contexts',b'').splitlines()]
    if [r for r in rows if r and r[0]==b'/dev/block/by-name/misc'] != [RULE.encode().split()]:
        raise ValueError('Missing or ambiguous recovery misc label')

if __name__=='__main__': install(Path(sys.argv[1]))
