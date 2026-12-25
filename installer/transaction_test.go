package main

import (
	"bytes"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestTransaction(t *testing.T) {
	d := t.TempDir()
	p := filepath.Join(d, "partition")
	save := p + ".saved"
	orig := make([]byte, size)
	candidate := bytes.Repeat([]byte{9}, size)
	must(os.WriteFile(p, orig, 0600))
	calls := 0
	fail := func(path string, b []byte) error {
		calls++
		if calls == 1 {
			must(os.WriteFile(path, b, 0600))
			return fmt.Errorf("simulated readback failure")
		}
		return writeImage(path, b)
	}
	if transaction(p, save, orig, candidate, func() {}, fail) == nil || calls != 2 || !bytes.Equal(readImage(p), orig) || !bytes.Equal(readImage(save), orig) {
		t.Fatal("rollback")
	}
	if transaction(p, save, orig, candidate, func() {}, fail) == nil || calls != 2 {
		t.Fatal("backup overwrite")
	}
	if transaction(p, save+"2", orig, candidate, func() { must(os.WriteFile(p, candidate, 0600)) }, fail) == nil || calls != 2 {
		t.Fatal("stale input")
	}
	must(os.WriteFile(p, orig, 0600))
	must(transaction(p, save+"3", orig, candidate, func() {}, writeImage))
	if !bytes.Equal(readImage(p), candidate) {
		t.Fatal("write failed")
	}
}
