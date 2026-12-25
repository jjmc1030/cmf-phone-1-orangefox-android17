package main

import (
	"crypto/sha256"
	"fmt"
	"io"
	"os"
)

// Scope this review build to the observed Tetris slot and Infinity X OTA.
// These are artifact identity checks. They do not alter AVB or its settings.
func approved(slot, src, dst, kernel, metadata string) bool {
	const result = "d5b118f7451eec8da241f90a985edfc19f085869ec762a77fa3450bfe247faf4"
	switch src {
	case "a679fa3cf2bc84d266cc5374ca9da8bc3b8e12d6c0344157536022fca49def67",
		"594a31db7cb38558c513df3075642bacedb08d79f9df3528b5e8a7c76fc543a5", result:
	default:
		return false
	}
	return slot == "_a" && dst == result &&
		kernel == "c03d37d1c0769b2bb6de7ca6fe04c8f9c8bb2be9d76a16496d8a3e9045ce5e20" &&
		metadata == "0e7c60ea0ebe64346496bb449fcec215d1bdfb957144e8ef46d9bec691feeae4"
}
func digestPrefix(path string, n int64) string {
	f, e := os.Open(path)
	must(e)
	defer f.Close()
	h := sha256.New()
	_, e = io.CopyN(h, f, n)
	must(e)
	return fmt.Sprintf("%x", h.Sum(nil))
}
func checkProfile(slot string, src, dst []byte) {
	check(slot == "_a", "only slot A has hardware evidence")
	check(approved(slot, sum(src), sum(dst), digestPrefix("/dev/block/by-name/boot"+slot, size),
		digestPrefix("/dev/block/by-name/vbmeta"+slot, 8192)), "unverified ROM or image combination")
}
