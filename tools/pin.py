"""Generate the local manifest for a freshly initialized fox_16.0 checkout."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
from provenance import ROOT, projects

def pin(tree):
    source=(ROOT/'resolved.xml').read_bytes()
    ids=projects(source)
    if len(ids)!=415 or any(len(r)!=40 for r in ids.values()):
        raise ValueError('Expected 415 resolved project IDs')
    overlay=ET.Element('manifest')
    for item in ET.fromstring(source).iter('project'):
        name=item.attrib['name']
        path=item.get('path',name)
        ET.SubElement(overlay,'extend-project',name=name,path=path,revision=ids[path])
    folder=tree/'.repo/local_manifests'
    folder.mkdir(exist_ok=True)
    ET.indent(overlay)
    with (folder/'tetris-pins.xml').open('xb') as f:
        ET.ElementTree(overlay).write(f,encoding='utf-8',xml_declaration=True)

if __name__=='__main__': pin(Path(sys.argv[1]))
