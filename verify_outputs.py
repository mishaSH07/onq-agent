"""Read-only checks against the actual archive; never initializes or changes Store."""
import os,json,sqlite3,hashlib
from pathlib import Path
from pypdf import PdfReader

state=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'onQ Library'
db=sqlite3.connect('file:'+(state/'library.sqlite3').as_posix()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
root=Path(json.loads(db.execute("SELECT value FROM settings WHERE key='library'").fetchone()[0]))
report=[]
for c in db.execute('SELECT id,data FROM courses'):
    course=json.loads(c['data'])
    if not course['enabled']: continue
    release=db.execute('SELECT * FROM releases WHERE course=? ORDER BY created DESC LIMIT 1',(c['id'],)).fetchone()
    result={'course':course['name'],'release':release['id'] if release else None,'sampled_pages':0,'verified_originals':0,'verified_bundle_files':0,'notebook_cells_checked':0,'office_pages_checked':0,'errors':[]}
    for version in db.execute('SELECT v.path,v.hash FROM versions v JOIN items i ON i.id=v.item WHERE i.course=?',(c['id'],)):
        path=root/version['path']
        if not path.is_file(): result['errors'].append('Missing original: '+version['path']);continue
        with path.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=version['hash']:result['errors'].append('Original hash mismatch: '+version['path'])
        else:result['verified_originals']+=1
    if release:
        manifest=json.loads(release['manifest'])
        text_cache={}; pdf_cache={}
        for bundle in manifest['files']:
            path=root/release['path']/bundle['name']
            if not path.is_file():result['errors'].append('Missing bundle: '+bundle['name']);continue
            with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
            if actual!=bundle['hash']:result['errors'].append('Bundle hash mismatch: '+bundle['name'])
            else:result['verified_bundle_files']+=1
        sampled=set()
        for mapping in [m for m in manifest['mapping'] if 'bundle' in m and 'page' not in m]:
            source=db.execute('SELECT v.path FROM versions v JOIN items i ON i.id=v.item AND i.current_hash=v.hash WHERE i.id=?',(mapping['item'],)).fetchone()
            if not source:continue
            path=root/source['path']
            if path.suffix.lower()!='.ipynb':continue
            notebook=json.loads(path.read_text(encoding='utf-8-sig'))
            if mapping['bundle'] not in text_cache:
                text_cache[mapping['bundle']]=(root/release['path']/mapping['bundle']).read_text(encoding='utf-8')
            text=text_cache[mapping['bundle']]
            for cell in notebook.get('cells',[]):
                original=''.join(cell.get('source',[]))
                if original not in text:result['errors'].append('Notebook cell omitted: '+mapping['title'])
                result['notebook_cells_checked']+=1
        for mapping in [m for m in manifest['mapping'] if 'page' in m]:
            if mapping['item'] in sampled:continue
            source=db.execute('SELECT v.path FROM versions v JOIN items i ON i.id=v.item AND i.current_hash=v.hash WHERE i.id=?',(mapping['item'],)).fetchone()
            if not source: result['errors'].append('Missing original');continue
            p=root/source['path']
            office=p.suffix.lower() in ('.pptx','.docx')
            if office:
                sha=db.execute('SELECT current_hash FROM items WHERE id=?',(mapping['item'],)).fetchone()[0]
                p=root/'Converted'/(sha+'.pdf')
            if p.suffix.lower()!='.pdf': continue
            sampled.add(mapping['item'])
            original=PdfReader(p).pages[mapping['source_page']-1]
            if mapping['bundle'] not in pdf_cache:
                pdf_cache[mapping['bundle']]=PdfReader(root/release['path']/mapping['bundle'])
            merged=pdf_cache[mapping['bundle']].pages[mapping['page']-1]
            if original.mediabox!=merged.mediabox or original.extract_text()!=merged.extract_text():result['errors'].append('Page mismatch: '+mapping['title'])
            result['sampled_pages']+=1
            if office:result['office_pages_checked']+=1
    report.append(result)
print(json.dumps(report,indent=2))
