package main

import (
	"archive/zip"
	"bytes"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
)

var payloadHash string
var ui *os.File

func say(s string) {
	fmt.Println(s)
	if ui != nil {
		fmt.Fprintln(ui, "ui_print "+s+"\nui_print")
	}
}
func must(e error) {
	if e != nil {
		panic(e)
	}
}
func readFile(p string) []byte { b, e := os.ReadFile(p); must(e); return b }
func payload(path string) []byte {
	z, e := zip.OpenReader(path)
	must(e)
	defer z.Close()
	var data []byte
	for _, f := range z.File {
		if f.Name == "recovery.lz4" {
			check(data == nil && f.UncompressedSize64 > 0 && f.UncompressedSize64 < 48<<20, "invalid payload entry")
			r, e := f.Open()
			must(e)
			data, e = io.ReadAll(io.LimitReader(r, 48<<20))
			r.Close()
			must(e)
		}
	}
	check(sum(data) == payloadHash, "damaged or mismatched ZIP")
	return data
}
func prop(k string) string {
	for _, p := range []string{"/system/bin/getprop", "/sbin/getprop", "/bin/getprop"} {
		if v, e := exec.Command(p, k).Output(); e == nil {
			return strings.TrimSpace(string(v))
		}
	}
	panic("getprop unavailable")
}
func device() (string, string) {
	check(os.Getuid() == 0, "requires a custom recovery")
	_, e := os.Stat("/tmp/recovery.log")
	must(e)
	check(strings.EqualFold(prop("ro.product.device"), "Tetris"), "requires CMF Phone 1 (Tetris)")
	s := prop("ro.boot.slot_suffix")
	check(s == "_a" || s == "_b", "slot unavailable")
	boot := string(readFile("/proc/bootconfig"))
	val := func(k string) string {
		for _, line := range strings.Split(boot, "\n") {
			key, v, found := strings.Cut(line, "=")
			if found && strings.TrimSpace(key) == "androidboot."+k {
				return strings.Trim(strings.TrimSpace(v), "\"")
			}
		}
		return ""
	}
	check(val("slot_suffix") == s, "inconsistent active slot")
	check(val("verifiedbootstate") == "orange" || val("vbmeta.device_state") == "unlocked" || val("flash.locked") == "0", "cannot confirm unlocked bootloader")
	m := string(readFile("/proc/mounts"))
	for _, p := range []string{"/data", "/metadata"} {
		found := false
		for _, line := range strings.Split(m, "\n") {
			a := strings.Fields(line)
			if len(a) > 3 && a[1] == p && strings.HasPrefix(a[0], "/dev/block/") && (a[2] == "f2fs" || a[2] == "ext4") {
				found = true
			}
		}
		check(found, "mount "+p+" in recovery first")
	}
	status, err := exec.Command("/system/bin/bootctl", "get-snapshot-merge-status").Output()
	check(err == nil && strings.TrimSpace(string(status)) == "none", "bootctl cannot confirm idle OTA status")
	for _, p := range []string{"/metadata/ota/state", "/metadata/ota/merge_state"} {
		info, e := os.Lstat(p)
		check(os.IsNotExist(e) || (e == nil && info.Mode().IsRegular() && info.Size() == 0), "OTA state active or unreadable; finish the update before installing")
	}
	target := "/dev/block/by-name/vendor_boot" + s
	info, e := os.Stat(target)
	must(e)
	check(info.Mode()&(os.ModeDevice|os.ModeCharDevice) == os.ModeDevice, "expected a block device")
	f, e := os.Open(target)
	must(e)
	defer f.Close()
	n, e := f.Seek(0, 2)
	must(e)
	check(n == size, "unexpected partition size")
	return target, s
}
func readImage(p string) []byte {
	f, e := os.Open(p)
	must(e)
	defer f.Close()
	b := make([]byte, size)
	_, e = io.ReadFull(f, b)
	must(e)
	return b
}
func backup(path string, b []byte) error {
	f, e := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if e != nil {
		return e
	}
	_, e = f.Write(b)
	if e == nil {
		e = f.Sync()
	}
	closeErr := f.Close()
	if e != nil {
		return e
	}
	if closeErr != nil {
		return closeErr
	}
	d, e := os.Open(filepath.Dir(path))
	if e != nil {
		return e
	}
	defer d.Close()
	if e = d.Sync(); e != nil {
		return e
	}
	saved, e := os.ReadFile(path)
	if e != nil {
		return e
	}
	if !bytes.Equal(b, saved) {
		return fmt.Errorf("backup verification failed")
	}
	return nil
}
func writeImage(path string, b []byte) error {
	f, e := os.OpenFile(path, os.O_RDWR|syscall.O_SYNC, 0)
	if e != nil {
		return e
	}
	defer f.Close()
	if _, e = f.WriteAt(b, 0); e != nil {
		return e
	}
	if e = f.Sync(); e != nil {
		return e
	}
	h := make([]byte, 1<<20)
	for i := 0; i < size; i += len(h) {
		if _, e = f.ReadAt(h, int64(i)); e != nil {
			return e
		}
		if !bytes.Equal(h, b[i:i+len(h)]) {
			return fmt.Errorf("readback failed")
		}
	}
	return nil
}
func transaction(path, save string, b, r []byte, guard func(), write func(string, []byte) error) error {
	if bytes.Equal(b, r) {
		say("Already installed. No changes.")
		return nil
	}
	if e := backup(save, b); e != nil {
		return e
	}
	say("Verified backup: " + save)
	guard()
	if !bytes.Equal(readImage(path), b) {
		return fmt.Errorf("partition changed during preparation")
	}
	if e := write(path, r); e != nil {
		say("Write failed. Attempting to restore the original.")
		if err := write(path, b); err != nil {
			return fmt.Errorf("RESTORE FAILED. Stay in recovery and copy the backup to a PC: %v", err)
		}
		return fmt.Errorf("original restored after failed installation: %v", e)
	}
	say("Verified " + path + ". Reboot to recovery to test OrangeFox.")
	return nil
}
func run() {
	a := os.Args
	check(len(a) >= 3, "usage: --check ZIP or --install ZIP")
	dry := a[1] == "--check"
	path := a[2]
	if !dry && a[1] != "--install" {
		check(len(a) == 4 && a[1] == "3", "unexpected recovery API")
		fd, e := strconv.Atoi(a[2])
		must(e)
		check(fd > 0, "invalid status pipe")
		ui = os.NewFile(uintptr(fd), "status")
		path = a[3]
	} else {
		check(len(a) == 3, "invalid arguments")
	}
	say("OrangeFox R12.0 | CMF Phone 1 | Android 17")
	target, slot := device()
	fox := payload(path)
	b := readImage(target)
	r, e := repack(b, fox)
	must(e)
	again, e := repack(r, fox)
	must(e)
	check(bytes.Equal(r, again), "candidate verification failed")
	checkProfile(slot, b, r)
	say("Current vendor_boot" + slot + ": " + sum(b))
	say("Candidate: " + sum(r))
	dir := "/data/media/0"
	st, e := os.Lstat(dir)
	must(e)
	check(st.IsDir(), "unlock internal storage first")
	save := dir + "/Tetris-vendor_boot" + slot + "-" + sum(b)[:12] + "-" + strconv.Itoa(os.Getpid()) + ".img"
	if dry {
		say("Preflight passed. No changes.")
		return
	}
	must(transaction(target, save, b, r, func() { t, s := device(); check(t == target && s == slot, "device changed"); checkProfile(s, b, r) }, writeImage))
}
func main() {
	defer func() {
		if e := recover(); e != nil {
			say(fmt.Sprintf("Stopped: %v", e))
			os.Exit(1)
		}
	}()
	run()
}
