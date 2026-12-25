package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"fmt"
	"strings"
)

const size = 64 << 20

var le = binary.LittleEndian
var be = binary.BigEndian

func sum(b []byte) string { return fmt.Sprintf("%x", sha256.Sum256(b)) }
func align(n int) int     { return (n + 4095) &^ 4095 }
func zero(b []byte) bool {
	for _, v := range b {
		if v != 0 {
			return false
		}
	}
	return true
}
func check(ok bool, msg string) {
	if !ok {
		panic(msg)
	}
}
func hashBody(salt, body []byte) []byte {
	h := sha256.New()
	h.Write(salt)
	h.Write(body)
	return h.Sum(nil)
}
func legacy(b []byte) bool {
	if len(b) < 9 || le.Uint32(b) != 0x184c2102 {
		return false
	}
	for p := 4; p < len(b); {
		if p+4 > len(b) {
			return false
		}
		n := int(le.Uint32(b[p:]))
		p += 4
		if n < 1 || n > 8421520 || p+n > len(b) {
			return false
		}
		p += n
	}
	return true
}

// Only the Tetris two-fragment layout with a local NONE/SHA256 footer.
func repack(b, fox []byte) (result []byte, err error) {
	defer func() {
		if e := recover(); e != nil {
			result = nil
			err = fmt.Errorf("unsupported image: %v", e)
		}
	}()
	u := func(i int) int { return int(le.Uint32(b[i:])) }
	check(len(b) == size && string(b[:8]) == "VNDRBOOT" && u(8) == 4 && u(12) == 4096 && u(2096) == 2128 && u(2112) == 216 && u(2116) == 2 && u(2120) == 108, "vendor_boot header")
	n, d, c := u(24), u(2100), u(2124)
	dt := 4096 + align(n)
	tab := dt + align(d)
	end := tab + 4096 + align(c)
	check(d > 0 && c > 0 && end <= size-69632 && zero(b[4096+n:dt]) && zero(b[dt+d:tab]) && zero(b[tab+216:tab+4096]) && zero(b[tab+4096+c:end]), "padding")
	check(sum(b[dt:dt+d]) == "c8b0ec24d4573c03706717d02520f1f7438d7764466a8918a54052039748da35", "unverified device tree")
	p := u(tab)
	check(p > 0 && p < n && u(tab+4) == 0 && u(tab+108) == n-p && u(tab+112) == p && sum(b[tab+8:tab+108]) == "17bc51c088edde5ab1da2f36cac94f7ac9d45a9e23c18ae7d5332a0bafd66f34" && sum(b[tab+116:tab+216]) == "62b46ea965f65207682be2ae26e6eedf8eb861fde169df298ba946f08f3852a1", "ramdisk table")
	check(legacy(b[4096+p:4096+n]) && legacy(fox), "recovery compression")
	f := b[size-64:]
	check(string(f[:4]) == "AVBf" && be.Uint32(f[4:]) == 1 && be.Uint32(f[8:]) == 0 && be.Uint64(f[12:]) == uint64(end) && be.Uint64(f[20:]) == uint64(end) && be.Uint64(f[28:]) == 640 && zero(f[36:]) && zero(b[end+640:size-64]), "footer")
	v := b[end : end+640]
	check(string(v[:4]) == "AVB0" && be.Uint64(v[12:]) == 0 && be.Uint64(v[20:]) == 384 && zero(v[28:64]) && be.Uint64(v[64:]) == be.Uint64(v[104:]) && zero(v[72:80]) && be.Uint64(v[80:]) == be.Uint64(v[104:]) && zero(v[88:104]), "signed or unknown AVB policy")
	l := be.Uint64(v[104:])
	check(l >= 208+32 && l <= 384 && zero(v[256+l:]), "descriptor length")
	h := v[256:464]
	check(be.Uint64(h) == 2 && be.Uint64(h[8:]) == 192 && be.Uint64(h[16:]) == uint64(end) && string(h[24:30]) == "sha256" && zero(h[30:56]) && be.Uint32(h[56:]) == 11 && be.Uint32(h[60:]) == 32 && be.Uint32(h[64:]) == 32 && zero(h[68:132]) && string(h[132:143]) == "vendor_boot" && h[207] == 0, "hash descriptor")
	check(bytes.Equal(h[175:207], hashBody(h[143:175], b[:end])), "source digest")
	prop := v[464 : 256+l]
	check(be.Uint64(prop) == 0 && be.Uint64(prop[8:]) == uint64(len(prop)-16) && be.Uint64(prop[16:]) == 41 && be.Uint64(prop[24:]) <= 100 && string(prop[32:74]) == "com.android.build.vendor_boot.fingerprint\x00", "fingerprint descriptor")
	fp := string(prop[74 : 74+be.Uint64(prop[24:])])
	check(strings.Contains(strings.ToLower(fp), "/tetris:17/") && zero(prop[74+len(fp):]) && len(prop) > 74+len(fp), "requires Tetris Android 17 fingerprint")
	newN := p + len(fox)
	newDT := 4096 + align(newN)
	newEnd := newDT + (end - dt)
	check(newEnd <= size-69632, "partition overflow")
	out := make([]byte, size)
	copy(out, b[:4096+p])
	le.PutUint32(out[24:], uint32(newN))
	copy(out[4096+p:], fox)
	copy(out[newDT:], b[dt:end])
	le.PutUint32(out[newDT+tab-dt+108:], uint32(len(fox)))
	copy(out[newEnd:], v)
	leFooter := out[size-64:]
	copy(leFooter, f)
	be.PutUint64(leFooter[12:], uint64(newEnd))
	be.PutUint64(leFooter[20:], uint64(newEnd))
	nh := out[newEnd+256:]
	be.PutUint64(nh[16:], uint64(newEnd))
	copy(nh[175:], hashBody(h[143:175], out[:newEnd]))
	return out, nil
}
