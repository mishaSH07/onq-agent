"""Durable desktop-publishing outbox. Queuing is never proof of a cloud upload."""
import json
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from .compact_sources import compact_sources
from .publisher import plan_replacement, project_url
from .store import digest,now

class HarnessJobs:
    def __init__(self,store):self.store=store

    @staticmethod
    def decode(row):
        return {**json.loads(row['data']),**{k:row[k] for k in ('id','course','project','release','status','trigger','created','updated','error')}}

    def list(self):
        return [self.decode(row) for row in self.store.rows('SELECT * FROM harness_jobs ORDER BY created DESC')]

    def get(self,jid):
        rows=self.store.rows('SELECT * FROM harness_jobs WHERE id=?',(jid,))
        if not rows:raise ValueError('Harness job not found')
        return self.decode(rows[0])

    def validate(self,jid,c):
        job=self.get(jid);release=self.store.latest(c['id'])
        if job['course']!=c['id'] or job['project']!=project_url(c['project']) or not release or job['release']!=release['id']:
            raise ValueError('Job destination or current release changed; queue a fresh job')
        folder=(self.store.root/job['path']).resolve()
        if not folder.is_relative_to(self.store.root):raise ValueError('Job is outside the library')
        for f in job['files']:
            path = (folder / f['upload_name']).resolve()
            if (Path(f['upload_name']).name != f['upload_name'] or path.parent != folder
                    or path.stat().st_size != f['size'] or digest(path.read_bytes()) != f['hash']):
                raise ValueError('Prepared job hash mismatch; no desktop actions allowed')
        return job

    def plan(self, jid, course, project, remote, owned, limits):
        job = self.validate(jid, course)
        if project != job['project'] or job.get('format') != 'compact-v1':
            raise ValueError('Replacement requires the exact saved project and a compact snapshot.')
        return plan_replacement(remote, owned, job['files'], limits)

    def snapshot(self,c,release):
        source_root=(self.store.root/release['path']).resolve()
        if not source_root.is_relative_to(self.store.root):raise ValueError('Bundle is outside the library')
        max_bytes = int(self.store.setting('max_pdf_mb')) * 1024 * 1024
        sources = compact_sources(source_root, json.loads(release['manifest']), max_bytes)
        prepared = []
        relative = Path('Harness Queue') / c['id'] / uuid.uuid4().hex
        folder = self.store.root / relative
        folder.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as temporary:
            staging = Path(temporary) / 'snapshot'
            staging.mkdir()
            for name, data in sources:
                sha = digest(data)
                upload_name = f'onqa-{c["id"][:8]}-{sha[:12]}-{name}'
                (staging / upload_name).write_bytes(data)
                prepared.append({'name': name, 'hash': sha, 'size': len(data), 'upload_name': upload_name})
            staging.rename(folder)
        payload = {'course_name': c['name'], 'path': str(relative), 'files': prepared, 'format': 'compact-v1'}
        return payload

    def enqueue(self,c,trigger='manual'):
        if trigger not in ('manual','schedule'):raise ValueError('Unknown sync trigger')
        if not c.get('project'):return None
        project=project_url(c['project']);release=self.store.latest(c['id'])
        if not release:return None
        # Keep remote verification independent from manual upload receipts. On its first
        # connection the real adapter must reconcile the whole set before marking current.
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("UPDATE harness_jobs SET status='superseded',updated=? WHERE course=? AND status IN ('waiting-configuration','queued','needs-auth') AND (project<>? OR release<>?)",(now(),c['id'],project,release['id']))
            row=db.execute('SELECT * FROM harness_jobs WHERE course=? AND project=? AND release=?',(c['id'],project,release['id'])).fetchone()
            if row:
                try:
                    job = self.validate(row['id'], c)
                    if job.get('format') != 'compact-v1':
                        raise ValueError('Prepare a compact snapshot of the existing release.')
                except (ValueError,OSError):
                    previous=json.loads(row['data']);payload=self.snapshot(c,release)
                    payload['previous_paths']=previous.get('previous_paths',[])+[previous['path']]
                    db.execute("UPDATE harness_jobs SET data=?,status='waiting-configuration',updated=?,error=? WHERE id=?",
                      (json.dumps(payload),now(),'Prepared compact snapshot; no cloud upload attempted.',row['id']))
                    row=db.execute('SELECT * FROM harness_jobs WHERE id=?',(row['id'],)).fetchone()
                if row['status']=='superseded':
                    db.execute("UPDATE harness_jobs SET status='waiting-configuration',updated=? WHERE id=?",(now(),row['id']))
                    row=db.execute('SELECT * FROM harness_jobs WHERE id=?',(row['id'],)).fetchone()
                return self.decode(dict(row))
            jid=uuid.uuid4().hex;payload=self.snapshot(c,release)
            created=now()
            db.execute('INSERT INTO harness_jobs VALUES (?,?,?,?,?,?,?,?,?,?)',
              (jid,c['id'],project,release['id'],'waiting-configuration',trigger,created,created,json.dumps(payload),
               'Select and configure a desktop harness. No cloud upload has been attempted.'))
            row=db.execute('SELECT * FROM harness_jobs WHERE id=?',(jid,)).fetchone()
            return self.decode(dict(row))
