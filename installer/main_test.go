package main

import (
	"bytes"
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestImages(t *testing.T) {
	root := os.Getenv("TETRIS_WORK")
	if root == "" {
		t.Skip("local ROM fixtures required")
	}
	read := func(p string) []byte {
		b, e := os.ReadFile(p)
		if e != nil {
			t.Fatal(e)
		}
		return b
	}
	fix := read(filepath.Join(root, "../outputs/OrangeFox-Fix2/Fix2.lz4"))
	for _, p := range []string{"test43", "bliss-check", "bliss-gapps"} {
		b := read(filepath.Join(root, p, "stock.img"))
		r, e := repack(b, fix)
		if e != nil {
			t.Fatal(p, e)
		}
		if p == "test43" && fmt.Sprintf("%x", sha256.Sum256(r)) != "77816e68f5b1341b7cba42cdc7d71881290b4b86fd6c98c3c039f3992fe8416b" {
			t.Fatal("wrong output")
		}
		again, e := repack(r, fix)
		if e != nil || !bytes.Equal(r, again) {
			t.Fatal("unstable", p, e)
		}
		for _, i := range []int{0, 24, 4096, len(b) - 64, len(b) - 1} {
			b[i] ^= 1
			if _, e = repack(b, fix); e == nil {
				t.Fatal("accepted mutation", i)
			}
			b[i] ^= 1
		}
		if _, e = repack(b[:512], fix); e == nil {
			t.Fatal("short")
		}
	}
}
