"""Stage a dedicated, clean Linux repo checkout. Never run on a shared tree."""
import json, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = json.loads((HERE / 'sources.json').read_text())

def verify(path, sha):
    def git(*args):
        return subprocess.run(['git','-C',str(path),*args], capture_output=True, text=True)
    result = git('rev-parse','HEAD')
    status = git('status','--porcelain')
    if result.returncode or result.stdout.strip()!=sha or status.returncode or status.stdout:
        raise ValueError(f'{path}: need clean checkout of {sha}')

def inputs(path):
    kernel = path/'Tetris-kernel'
    required = ['Image','dtbo.img','dtbs/mt6878.dtb','vendor_boot/modules.load',
                'vendor_boot/modules.load.recovery']
    files = [kernel/x for x in required] + [path/'recovery.fstab',path/'vendor_boot.sha256']
    for f in files:
        if not f.is_file() or not f.stat().st_size:
            raise ValueError(f'Missing authorized local input: {f}')
    for listing in files[3:5]:
        for line in listing.read_text().splitlines():
            name=line.partition('#')[0].strip()
            if name and not (kernel/'vendor_boot'/Path(name).name).is_file():
                raise ValueError('Missing module '+name)

def edit(text, old, new):
    if text.count(old)!=1:
        raise ValueError('Upstream drift: '+old)
    return text.replace(old,new)

def aidl(text):
    # Tetris already declares the device HAL in vendor/etc/vintf/manifest.xml.
    return edit(text,'    vintf_fragment_modules: ["android.hardware.boot-service.default.xml.recovery"],\n','')

def port(core):
    # Dedicated lab build. Guard normal user-facing install and wipe paths.
    adb=(core/'twrpinstall/adb_install.cpp').read_text()
    if 'Restoring MTP would wait' not in adb or 'signal(SIGPIPE, SIG_DFL)' in adb:
        raise ValueError('Sideload fixes missing')
    guarded={
        'partitionmanager.cpp':['int TWPartitionManager::Format_Data(void)',
            'int TWPartitionManager::Factory_Reset(void)',
            'int TWPartitionManager::Wipe_Media_From_Data(void)',
            'bool TWPartitionManager::Flash_Image(string& path, string& filename)'],
        'partition.cpp':['bool TWPartition::Wipe(string New_File_System)',
            'bool TWPartition::Wipe_Encryption()',
            'bool TWPartition::Flash_Image(PartitionSettings *part_settings)'],
        'twrpinstall/twinstall.cpp':['int TWinstall_zip(const char *path, int *wipe_cache, bool check_for_digest)']}
    changes={}
    for file, funcs in guarded.items():
        p=core/file
        s=p.read_text()
        for func in funcs:
            install=func.startswith('int TWinstall')
            head=func+('\n{' if install else ' {')
            s=edit(s,head,head+'\n\tLOGERR("Tetris lab build: operation unavailable\\n");\n\treturn '+('INSTALL_ERROR' if install else 'false')+';')
        if file=='partitionmanager.cpp':
            anchor='\t\t\tif (android::vold::fscrypt_mount_metadata_encrypted('
            s=edit(s,anchor,'''\t\t\t// Wait for the Tetris recovery init service before metadata unlock.
\t\t\tfor (int i = 0; i < 150 && android::base::GetProperty("recovery.trustonic.ready", "0") != "1"; ++i)
\t\t\t\tusleep(100000);
\t\t\tif (android::base::GetProperty("recovery.trustonic.ready", "0") != "1") {
\t\t\t\tLOGINFO("Tetris: Trustonic unavailable, leaving data locked\\n");
\t\t\t\treturn;
\t\t\t}
'''+anchor)
        changes[p]=s
    p=core/'prebuilt/Android.mk'
    anchor='$(TARGET_RECOVERY_ROOT_OUT)/system/etc/selinux/plat_keystore2_key_contexts\n'
    changes[p]=edit(p.read_text(),anchor,anchor.rstrip()+' && \\\n    cp $(TARGET_OUT_ETC)/task_profiles.json $(TARGET_RECOVERY_ROOT_OUT)/system/etc/task_profiles.json\n')
    from apex_fix import fixed
    p=core/'twrpApex.cpp'
    changes[p]=fixed(p)
    return changes

def stage(tree):
    from provenance import lock,inventory,INPUTS
    cmf=tree.parent/'cmf'
    local=tree.parent/'inputs'
    for folder,key in [('.repo/manifests','manifest'),('bootable/recovery','bootable/recovery'),
                       ('vendor/recovery','vendor/recovery')]:
        verify(tree/folder,PIN[key])
    verify(cmf,PIN['cmf'])
    lock(tree)
    inputs(local)
    if inventory(local)!=INPUTS: raise ValueError('unreviewed input set')
    target=tree/'device/nothing/Tetris'
    k=target.with_name('Tetris-kernel')
    if target.exists() or k.exists():
        raise ValueError('Refusing to replace an existing device tree')
    mods=port(tree/'bootable/recovery')
    patch=cmf/'recovery/patches/android16-health-vintf-v15.patch'
    git=['git','-C',str(tree/'hardware/interfaces'),'apply']
    subprocess.run(git+['--check',str(patch)],check=True)
    service=tree/'hardware/interfaces/boot/aidl/default/Android.bp'
    if 'name: "android.hardware.boot-service.default_recovery"' not in service.read_text():
        raise ValueError('Missing standard AIDL boot control')
    mods[service]=aidl(service.read_text())
    shutil.copytree(cmf/'recovery/device/nothing/Tetris',target,symlinks=True,
                    ignore=shutil.ignore_patterns('bootctrl'))
    shutil.copytree(local/'Tetris-kernel',k)
    shutil.copy2(local/'vendor_boot.sha256',target/'stock.sha256')
    from misc_label import install
    install(target)
    fstab=target/'recovery/root/recovery.fstab'
    rows=fstab.read_text().splitlines()
    for mount,block in [('/metadata','metadata'),('/data','userdata')]:
        def matches(line):
            return line.split()[:3]==['/dev/block/by-name/'+block,mount,'f2fs']
        source=[r for r in (local/'recovery.fstab').read_text().splitlines() if matches(r)]
        if len(source)!=1 or sum(map(matches,rows))!=1:
            raise ValueError('Incompatible mount '+mount)
        rows=[source[0] if matches(r) else r for r in rows]
    fstab.write_text('\n'.join(rows)+'\n')
    board=target/'BoardConfig.mk'
    board.write_text(edit(board.read_text(),'BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3','')
                     .replace('TARGET_KERNEL_SOURCE := $(KERNEL_PATH)/kernel-headers',''))
    subprocess.run(git+[str(patch)],check=True)
    for p,s in mods.items():
        p.write_text(s)
    print('Staged lab sources. Use only the recovery fragment from build output.')

if __name__=='__main__':
    stage(Path(sys.argv[1]).resolve())
