"""Render a real original and the mapped bundled page for visual inspection."""
exec(open('verify_outputs.py',encoding='utf-8').read().split('report=[]')[0])
import pymupdf
release=db.execute('SELECT * FROM releases WHERE course=? ORDER BY created DESC LIMIT 1',('d812d7650813483aab535a9cbf2311a9',)).fetchone()
m=next(x for x in json.loads(release['manifest'])['mapping'] if 'page' in x)
source=db.execute('SELECT v.path FROM versions v JOIN items i ON i.id=v.item AND i.current_hash=v.hash WHERE i.id=?',(m['item'],)).fetchone()
for name,path,page in [('original',root/source['path'],m['source_page']-1),('bundle',root/release['path']/m['bundle'],m['page']-1)]:
    doc=pymupdf.open(path)
    doc[page].get_pixmap(matrix=pymupdf.Matrix(1,1)).save('evidence/'+name+'.png')
