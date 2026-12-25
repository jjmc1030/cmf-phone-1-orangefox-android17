# RC2 revised validation

## Hardware scope

One CMF Phone 1, Tetris A015, unlocked, active slot A, Project Infinity X 4.3 Vanilla Android 17 build 1796670715. The RC2 recovery payload was previously installed and booted on this phone. The owner confirmed touchscreen input, moving clock and a harmless ZIP installation. Repeated recovery boots, a live theme reload, data decryption, CTS shim and tzdata mounts and normal Android startup passed.

## Revised installer

The revision updates the installer only. The old ZIP included a local build path in its Go metadata. The revised updater uses a named module and path trimming, checks an explicit image profile and preserves the RC2 ramdisk.

1. A fresh 64 MiB backup matched the active vendor_boot_a. Read-only preflight of the released updater accepted the phone's existing RC2 image.
2. In a private mount namespace in recovery, a RAM-backed loop device substituted a verified RC1 copy for vendor_boot_a. The backup directory was redirected to RAM. The installer ran through its recovery API entry point, produced an exact RC1 backup, and wrote and verified the expected RC2 result. Running the installer again reported no changes.
3. Restoring the temporary backup reproduced the original RC1 digest. The actual vendor_boot_a hash remained unchanged. Android booted normally without a new crash record.
4. Host tests covered image parsing, simulated failed writes, backup conflicts and rollback. The profile tests passed natively and in ARM64 emulation. Rebuilding the published updater produced the same ZIP bytes.

**Limits.** This revision has not written the physical partition. The temporary-copy test does not demonstrate power-loss recovery. Other ROMs, slot B, PIN-protected decryption, real ROM installation, formatting and OTA transitions are unqualified. The installer deliberately refuses unknown profiles.

| Item | SHA-256 |
|---|---|
| RC1 temporary input | `594a31db7cb38558c513df3075642bacedb08d79f9df3528b5e8a7c76fc543a5` |
| RC2 vendor_boot_a | `d5b118f7451eec8da241f90a985edfc19f085869ec762a77fa3450bfe247faf4` |
| Recovery fragment | `d57e13fd7875aa30767984d61b4f93a5ef886bc08f315bf17bd54dd159ee8dde` |
| Revised installer ZIP | `1920bef214aeb491929db07e914d42ebe6fade6064634a2e05c992c105ccbbbb` |
