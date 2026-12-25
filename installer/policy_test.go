package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestPolicy(t *testing.T) {
	root := os.Getenv("TETRIS_WORK")
	if root == "" {
		t.Fatal("set TETRIS_WORK to the local work directory")
	}
	digest := func(name string) string { return sum(readFile(filepath.Join(root, name))) }
	boot := digest("live43/boot.img")
	vb := digest("test43/vbmeta.img")
	candidate := digest("ziprc2/test43.img")
	base := digest("test43/stock.img")
	for _, pair := range [][2]string{{base, candidate}, {digest("../outputs/RC2-backup/vendor_boot_a-before-RC2.img"), candidate}, {candidate, candidate}} {
		if !approved("_a", pair[0], pair[1], boot, vb) {
			t.Fatal("known input refused")
		}
	}
	for _, p := range [][5]string{
		{"_b", base, candidate, boot, vb},
		{"_a", base, candidate, "wrong", vb},
		{"_a", base, candidate, boot, "wrong"},
		{"_a", "unknown", candidate, boot, vb},
		{"_a", base, "wrong", boot, vb},
		{"_a", digest("bliss-check/stock.img"), digest("ziprc2/bliss-check.img"), boot, vb},
		{"_a", digest("bliss-gapps/stock.img"), digest("ziprc2/bliss-gapps.img"), boot, vb},
	} {
		if approved(p[0], p[1], p[2], p[3], p[4]) {
			t.Fatal("unexpected approval", p)
		}
	}
}
