"""Optional low-memory Soong settings for a dedicated Android checkout."""
import sys
from pathlib import Path

path=Path(sys.argv[1])/'build/soong/ui/build/soong.go'
src=path.read_text()
anchor='invocationEnv := make(map[string]string)'
new=anchor+'''
	invocationEnv["GOMEMLIMIT"] = "10GiB"
	invocationEnv["GOMAXPROCS"] = "4"
	invocationEnv["GOGC"] = "35"'''
if new not in src:
    if src.count(anchor)!=1:
        raise SystemExit('Unexpected Soong source. Review memory configuration.')
    path.write_text(src.replace(anchor,new))
