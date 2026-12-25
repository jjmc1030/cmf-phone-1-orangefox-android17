# OrangeFox R12.0 for CMF Phone 1

**RC2 revised · Unofficial prerelease · Tetris / A015**

[Download the revised installer and source archives](https://github.com/jjmc1030/cmf-phone-1-orangefox-android17/releases/tag/vR12.0-rc2-revised) · [Build instructions](BUILD.md) · [Test record](TESTING.md) · [Kernel provenance](kernel/README.md)

This release is for **Project Infinity X 4.3 Vanilla, 7 December 2026, incremental 1796670715, slot A**. It is not a universal Android 17 installer. The revised updater rejects other slots, unrecognized boot images and untested combinations, including Bliss. Do not switch slots to get past a refusal.

The recovery fixes a startup stall, APEX loop mounting, and a freeze on the decryption status screen after a theme reload. The revised installer keeps the same RC2 recovery payload and checks the ROM's boot image, vbmeta prefix and candidate digest before writing. It preserves the platform ramdisk, DTB and boot configuration. It does not write the kernel, external vbmeta, expdb, system or slot B.

## Before installing

* Use an unlocked CMF Phone 1 with working recovery, decrypted internal storage, mounted metadata and no pending OTA. Keep at least 128 MiB free and charge the battery.
* Save the **current vendor_boot_a on a separate computer**. Confirm its SHA-256 matches the active partition. Keep the matching ROM, working USB cable and platform-tools available. An interrupted write can prevent booting.
* Only the exact stock, RC1 and RC2 vendor_boot inputs in [policy.go](installer/policy.go) are allowed. Fix 2 and other variants will stop. If you already have the tested RC2 image, there is no recovery update to apply.

## Install

1. Download **OrangeFox-R12-Tetris-InfinityX-4.3-RC2-revised.zip**. Check its SHA-256 against [SHA256SUMS.txt](SHA256SUMS.txt). GitHub's automatic source ZIP and all tar archives are for developers.
2. In a working custom recovery with ZIP support, decrypt storage and select the installer. It is unsigned. Never run it as a stock OTA or a Fastboot image. No wipe is required.
3. The installer checks the device, slot, merge status and images. On a changed image it saves and verifies a backup under `/data/media/0/Tetris-vendor_boot_a-…img` before writing. It verifies readback and attempts restoration after a detected write failure. Backups made by recovery may require recovery ADB to copy.
4. On success, reboot into recovery first. Check storage and navigation, then reboot Android. If restoration fails, stay in recovery and secure the backup. If any check fails, stop and investigate.

### Recovery ADB preflight

Run from the folder containing the verified installer, with just one phone connected in recovery. The following commands check compatibility without installing.

```sh
adb push OrangeFox-R12-Tetris-InfinityX-4.3-RC2-revised.zip /tmp/rc2.zip
adb shell 'unzip -p /tmp/rc2.zip META-INF/com/google/android/update-binary > /tmp/rc2-check && chmod 755 /tmp/rc2-check && /tmp/rc2-check --check /tmp/rc2.zip'
```

### Rollback

In bootloader Fastboot, check `fastboot devices` and `fastboot getvar current-slot`. Only if the same phone still uses slot A, the ROM has not changed, and your original backup hash matches, use `fastboot flash vendor_boot_a vendor_boot_a-before.img` with your verified backup filename. After a successful write use `fastboot reboot recovery`. Never restore another phone's backup or flash both slots.

## Source and attribution

The [device tree](device/nothing/Tetris), [installer](installer), [build tools](tools) and [source changes](patches) are included. Release assets include the corresponding recovery source snapshot, device tree and kernel sources. The [manifest](tools/resolved.xml) pins the upstream projects, including vendor resources and build tools.

Based on [OrangeFox](https://gitlab.com/OrangeFox/bootable/Recovery), [Team Win](https://github.com/TeamWin), [the earlier Tetris port](https://github.com/jjmc1030/cmf-phone-1-evox11-kernel-recovery/tree/42842fb72d9c04f155cda792a7cdf9eeedbcc512) and the work of the device and ROM maintainers. Preserve upstream notices. See [COPYING](COPYING), [third-party notices](tools/third_party), and the [Go license](installer/Go-LICENSE.txt). Kernel sources retain their own licenses. This project is unaffiliated with the official OrangeFox release team.
