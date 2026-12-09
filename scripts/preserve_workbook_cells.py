"""Merge Artifact Tool authored cells into the original XLSX, preserving native features.

Used only by build_workbook.mjs --input. Reads an explicit [{sheet,address}] list
on stdin; all replacement values are read from the Artifact Tool export.
"""
import argparse
import json
import os
import posixpath
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL='http://schemas.openxmlformats.org/officeDocument/2006/relationships'

def sheets(z):
    rels={x.attrib['Id']:x.attrib['Target'] for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    return {s.attrib['name']:(rels[s.attrib['{'+REL+'}id']].lstrip('/') if rels[s.attrib['{'+REL+'}id']].startswith('/') else posixpath.normpath('xl/'+rels[s.attrib['{'+REL+'}id']])) for s in ET.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet',NS)}

def merge(source,authored,edits):
    assert os.path.realpath(source)!=os.path.realpath(authored),'Original must be preserved'
    with zipfile.ZipFile(source) as original,zipfile.ZipFile(authored) as changed:
        source_parts=sheets(original);changed_parts=sheets(changed)
        shared=[]
        if 'xl/sharedStrings.xml' in changed.namelist():
            shared=[''.join(x.itertext()) for x in ET.fromstring(changed.read('xl/sharedStrings.xml'))]
        replacements={}
        for edit in edits:
            name,address=edit['sheet'],edit['address']
            assert re.fullmatch('[A-Z]+[1-9][0-9]*',address)
            doc=ET.fromstring(changed.read(changed_parts[name]))
            cell=next((c for c in doc.findall('s:sheetData/s:row/s:c',NS) if c.attrib['r']==address),None)
            assert cell is None or cell.find('s:f',NS) is None,'Migration only changes literal cells'
            value=None;typ=None
            if cell is not None:
                typ=cell.attrib.get('t')
                if typ=='s':value=shared[int(cell.find('s:v',NS).text)]
                elif typ=='inlineStr':value=''.join(t.text or '' for t in cell.findall('.//s:t',NS))
                else:
                    v=cell.find('s:v',NS);value=None if v is None else v.text
            assert typ in {None,'s','str','inlineStr'},'Only text/blank template cells are expected'
            replacements.setdefault(source_parts[name],[]).append((address,value))
        patched={}
        from xml.sax.saxutils import escape
        for part,values in replacements.items():
            xml=original.read(part).decode('utf-8')
            for address,value in values:
                pattern=r'<(?P<prefix>(?:[A-Za-z_][\w.-]*:)?)c\b(?=[^>]*\br="'+address+r'")(?P<attrs>[^>]*?)(?:\s*/>|>.*?</(?P=prefix)c>)'
                def replace(match):
                    attrs=re.sub(r'\s+t="[^"]*"','',match.group('attrs'))
                    prefix=match.group('prefix')
                    if value is None:return '<'+prefix+'c'+attrs+'/>'
                    return '<'+prefix+'c'+attrs+' t="inlineStr"><'+prefix+'is><'+prefix+'t xml:space="preserve">'+escape(value)+'</'+prefix+'t></'+prefix+'is></'+prefix+'c>'
                xml,count=re.subn(pattern,replace,xml,count=1,flags=re.S)
                assert count==1,(part,address,'source cell missing')
            patched[part]=xml.encode('utf-8')
        fd,tmp=tempfile.mkstemp(suffix='.xlsx',dir=os.path.dirname(os.path.abspath(authored)));os.close(fd)
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as out:
                for item in original.infolist():out.writestr(item,patched.get(item.filename,original.read(item.filename)))
            # Close source handles before replacing on Windows.
        except Exception:
            os.unlink(tmp);raise
    os.replace(tmp,authored)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True);p.add_argument('--authored',required=True)
    a=p.parse_args();merge(a.source,a.authored,json.loads(sys.stdin.buffer.read().decode('utf-8')))
