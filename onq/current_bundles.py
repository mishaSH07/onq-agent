"""Stable local views of exact compact upload snapshots, independent of publication.

Copies isolate editable Explorer files from immutable archives. A two-rename swap
can briefly make the path unavailable on Windows, but never exposes half a release.
The durable journal restores the previous directory or commits a complete new one.
"""
import json
import os
import re
import shutil
import uuid
from pathlib import Path

from filelock import FileLock

from .store import digest, safe


class CurrentBundles:
    def __init__(self, store):
        self.store = store

    def folder(self, course):
        key = 'current_bundle_folder_' + course['id']
        name = self.store.setting(key)
        if not name:
            match = re.match(r'^([a-z]+)\s*(\d+)\b', course['name'], re.I)
            name = ''.join(match.groups()).lower() if match else safe(course['name']).lower()
            for other in self.store.courses():
                if other['id'] != course['id'] and self.store.setting('current_bundle_folder_' + other['id']) == name:
                    raise ValueError('Current bundle folder belongs to another course.')
            self.store.set_setting(key, name)
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError('Invalid current bundle folder.')
        base = self.store.root/'Current Bundles'
        path = base/name
        self.no_link(base)
        self.no_link(path)
        return path

    @staticmethod
    def no_link(path):
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise ValueError('Current bundle paths cannot be links or junctions.')

    def metadata(self, course):
        if safe(course['id']) != course['id']:
            raise ValueError('Invalid course identifier.')
        path = self.store.root/'_current-bundles'/course['id']
        self.no_link(path.parent)
        self.no_link(path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def read(path, default=None):
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default

    @staticmethod
    def write(path, value):
        temporary = path.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)

    def tree(self, folder):
        if not folder.exists():
            return {}
        result = {}
        for path in folder.rglob('*'):
            self.no_link(path)
            if path.is_file():
                result[str(path.relative_to(folder))] = digest(path.read_bytes())
        return result

    def verify(self, folder, files):
        if not files:
            raise ValueError('No valid upload-ready files.')
        names = set()
        for entry in files:
            name = entry['upload_name']
            if Path(name).name != name or name in names or Path(name).suffix.lower() not in ('.pdf', '.md'):
                raise ValueError('Invalid upload-ready filename.')
            names.add(name)
            path = folder/name
            self.no_link(path)
            if path.stat().st_size != entry['size'] or digest(path.read_bytes()) != entry['hash']:
                raise ValueError('Upload-ready file changed; keeping the previous bundle.')

    def retire(self, folder, files, meta):
        # Only remove byte-identical owned files. Retain any unrelated/edited files
        # outside the visible view as an additional recovery copy, never delete them.
        if not folder.exists():
            return
        for entry in files:
            if Path(entry['upload_name']).name != entry['upload_name']:
                raise ValueError('Invalid owned bundle filename.')
            path = folder/entry['upload_name']
            self.no_link(path)
            if path.is_file() and digest(path.read_bytes()) == entry['hash']:
                path.unlink()
        if any(folder.iterdir()):
            history = meta/'preserved'
            history.mkdir(exist_ok=True)
            os.replace(folder, history/uuid.uuid4().hex)
        else:
            folder.rmdir()

    def recover(self, course):
        target = self.folder(course)
        meta = self.metadata(course)
        pending = self.read(meta/'pending.json')
        if not pending:
            return
        previous = meta/'previous'
        prepared = meta/'prepared'
        if not pending.get('ready', True):
            # No directory rename is allowed before this durable phase marker.
            # A crash immediately after journaling leaves the old view untouched.
            self.retire(prepared, pending['new']['files'], meta)
            (meta/'pending.json').unlink()
            return
        if previous.exists():
            if not target.exists():
                os.replace(previous, target)
            else:
                self.verify(target, pending['new']['files'])
                self.write(meta/'receipt.json', pending['new'])
                self.retire(previous, pending['old'].get('files', []), meta)
        elif not prepared.exists() and target.exists():
            # Initial creation was installed before its receipt was committed.
            self.verify(target, pending['new']['files'])
            self.write(meta/'receipt.json', pending['new'])
        self.retire(prepared, pending['new']['files'], meta)
        (meta/'pending.json').unlink()

    def refresh_course(self, course, trigger='manual'):
        with FileLock(str(self.store.state/'current-bundles.lock')):
            return self._refresh_course(course, trigger)

    def _refresh_course(self, course, trigger):
        from .harness_jobs import HarnessJobs
        self.recover(course)
        release = self.store.latest(course['id'])
        if not release:
            return None
        target = self.folder(course)
        meta = self.metadata(course)
        old = self.read(meta/'receipt.json', {})
        if not course.get('project') and old.get('release') == release['id'] and target.exists():
            self.verify(target, old['files'])
            return target
        harness = HarnessJobs(self.store)
        payload = harness.enqueue(course, trigger) if course.get('project') else harness.snapshot(course, release)
        source = (self.store.root/payload['path']).resolve()
        if not source.is_relative_to(self.store.root):
            raise ValueError('Upload snapshot is outside the library.')
        self.verify(source, payload['files'])
        receipt = {'course': course['id'], 'release': release['id'], 'files': payload['files']}
        if old == receipt and target.exists():
            self.verify(target, receipt['files'])
            return target
        before = self.tree(target)
        owned = {f['upload_name']: f['hash'] for f in old.get('files', [])}
        for name, sha in owned.items():
            if name in before and before[name] != sha:
                raise ValueError('An application-managed bundle file changed; preserve it before refreshing.')
        for entry in receipt['files']:
            if entry['upload_name'] in before and entry['upload_name'] not in owned:
                raise ValueError('An unrelated user file has an upload filename; keeping the previous bundle.')
        prepared = meta/'prepared'
        if prepared.exists():
            raise ValueError('Unjournaled preparation requires review; keeping the previous bundle.')
        journal = {'old': old, 'new': receipt, 'ready': False}
        self.write(meta/'pending.json', journal)
        try:
            prepared.mkdir()
            if target.exists():
                shutil.copytree(target, prepared, dirs_exist_ok=True)
            for name in owned:
                path = prepared/name
                if path.is_file():
                    path.unlink()
            for entry in receipt['files']:
                shutil.copy2(source/entry['upload_name'], prepared/entry['upload_name'])
            self.verify(prepared, receipt['files'])
            if self.tree(target) != before:
                raise ValueError('Current folder changed during preparation; keeping the previous bundle.')
            self.write(meta/'pending.json', {**journal, 'ready': True})
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                os.replace(target, meta/'previous')
                if self.tree(meta/'previous') != before:
                    os.replace(meta/'previous', target)
                    raise ValueError('Current folder changed during replacement.')
            os.replace(prepared, target)
            self.write(meta/'receipt.json', receipt)
            self.retire(meta/'previous', old.get('files', []), meta)
            (meta/'pending.json').unlink()
        except Exception:
            self.recover(course)
            raise
        return target

    def reconcile(self):
        errors = []
        for course in self.store.courses():
            if not self.store.latest(course['id']):
                continue
            try:
                self.refresh_course(course)
            except Exception as exc:
                errors.append((course, exc))
        return errors
