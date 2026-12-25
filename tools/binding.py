"""Pair local lab fragments with a ROM. This is a mix-up check, not authentication."""
import json, re
from image import check, read, digest

def bind(path,key,fragment):
    check(re.fullmatch(r'[a-f0-9]{64}',key),'invalid stock hash')
    meta=path.with_name(path.name+'.json')
    check(not meta.exists(),'binding already exists')
    with path.open('xb') as f: f.write(fragment)
    with meta.open('x') as f:
        json.dump(dict(stock=key,fragment=digest(fragment)),f,indent=2)

def verify_binding(path,key):
    info=json.loads(read(path.with_name(path.name+'.json')))
    data=read(path)
    check(info==dict(stock=key,fragment=digest(data)),'wrong ROM or altered fragment')
    return data
