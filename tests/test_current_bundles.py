import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from onq.bundles import build
from onq.current_bundles import CurrentBundles
from onq.harness_jobs import HarnessJobs
from onq.service import Service
from onq.store import Store, digest


@pytest.fixture
def prepared(tmp_path):
    store = Store(tmp_path/'state', tmp_path/'library')
    c = store.courses()[0]
    store.ingest(c, 'one', 'Lecture', 'https://example.test/one', b'# Content', 'one.md', 'lectures')
    build(store, c)
    return store, c, CurrentBundles(store)


def inventory(path):
    return {p.name: digest(p.read_bytes()) for p in path.iterdir() if p.is_file()}


def test_initial_exact_snapshot_and_disabled_course(prepared):
    store, c, current = prepared
    store.update_course(c['id'], enabled=False)
    path = current.refresh_course(store.course(c['id']))
    job = HarnessJobs(store).list()[0]
    assert path == store.root/'Current Bundles'/'cisc204'
    assert inventory(path) == {f['upload_name']: f['hash'] for f in job['files']}
    assert not store.course(c['id'])['enabled']


def test_replacement_removes_obsolete_and_keeps_user_files(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    (path/'personal.txt').write_text('keep')
    build(store, c, refresh=True)
    current.refresh_course(c)
    job = HarnessJobs(store).list()[0]
    assert inventory(path) == {**{f['upload_name']: f['hash'] for f in job['files']}, 'personal.txt': digest(b'keep')}
    assert not set(old) & set(inventory(path))


def test_subsequent_unchanged_sync_refreshes_without_original_duplicates(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    versions = store.rows('SELECT * FROM versions')
    service = Service(store)
    service.collector.collect = AsyncMock(return_value=(0, []))
    asyncio.run(service.run([c['id']], 'sync'))
    assert inventory(path) != old
    assert store.rows('SELECT * FROM versions') == versions


@pytest.mark.parametrize('failure', ['collection', 'generation'])
def test_failed_sync_preserves_last_valid(prepared, monkeypatch, failure):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    service = Service(store)
    service.collector.collect = AsyncMock(return_value=(0, []))
    if failure == 'collection':
        service.collector.collect.side_effect = OSError('offline')
    else:
        monkeypatch.setattr('onq.service.build', lambda *a, **k: (_ for _ in ()).throw(ValueError('conversion failed')))
    asyncio.run(service.run([c['id']], 'sync'))
    assert inventory(path) == old


def test_publishing_failure_does_not_block_local_refresh(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    service = Service(store)
    service.collector.collect = AsyncMock(return_value=(0, []))
    service.automatic_publishing = lambda c: True
    service.publish_job = AsyncMock(side_effect=OSError('remote unavailable'))
    asyncio.run(service.run([c['id']], 'sync'))
    assert inventory(path) != old
    assert store.rows('SELECT * FROM runs')[-1]['status'] == 'error'


@pytest.mark.parametrize('point', ['before-old', 'after-old', 'after-new'])
def test_interrupted_replacement_recovers_on_restart(prepared, monkeypatch, point):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    build(store, c, refresh=True)
    import onq.current_bundles as module
    replace = module.os.replace
    def interrupted(src, dst):
        if point == 'before-old' and str(dst).endswith('previous'):
            raise KeyboardInterrupt()
        result = replace(src, dst)
        if (point == 'after-old' and str(dst).endswith('previous') or
                point == 'after-new' and str(src).endswith('prepared')):
            raise KeyboardInterrupt()
        return result
    monkeypatch.setattr(module.os, 'replace', interrupted)
    with pytest.raises(KeyboardInterrupt): current.refresh_course(c)
    monkeypatch.setattr(module.os, 'replace', replace)
    restarted = CurrentBundles(Store(store.state))
    restarted.recover(c)
    assert inventory(path) == (old if point != 'after-new' else {f['upload_name']: f['hash'] for f in HarnessJobs(store).list()[0]['files']})
    restarted.refresh_course(c)
    assert inventory(path) == {f['upload_name']: f['hash'] for f in HarnessJobs(store).list()[0]['files']}


def test_modified_managed_file_blocks_replacement(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    file = next(path.iterdir())
    file.write_text('user changes')
    build(store, c, refresh=True)
    with pytest.raises(ValueError, match='changed'): current.refresh_course(c)
    assert file.read_text() == 'user changes'


def test_mapping_persists_and_collisions_block(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    store.update_course(c['id'], name='Renamed course')
    assert CurrentBundles(Store(store.state)).folder(store.course(c['id'])) == path
    other = store.courses()[1]
    other['name'] = 'CISC 204'
    with pytest.raises(ValueError, match='another course'): current.folder(other)


def test_local_preparation_without_project(prepared):
    store, c, current = prepared
    c['project'] = ''
    path = current.refresh_course(c)
    assert inventory(path)
    assert not HarnessJobs(store).list()


def test_replacement_copy_failure_keeps_last_valid(prepared, monkeypatch):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    build(store, c, refresh=True)
    monkeypatch.setattr('onq.current_bundles.shutil.copy2', lambda *a, **k: (_ for _ in ()).throw(OSError('disk full')))
    with pytest.raises(OSError): current.refresh_course(c)
    assert inventory(path) == old


def test_tampered_source_never_replaces_current(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    job = HarnessJobs(store).list()[0]
    (store.root/job['path']/job['files'][0]['upload_name']).write_bytes(b'bad')
    # enqueue repairs from the intact archived release, preserving exact names.
    current.refresh_course(c)
    assert inventory(path) == old


def test_all_four_folder_names_are_course_specific(prepared):
    store, c, current = prepared
    assert [current.folder(c).name for c in store.courses()] == ['cisc204', 'cisc220', 'cisc235', 'econ212']


def test_disabled_courses_not_collected_by_batch(prepared):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    for saved in store.courses(): store.update_course(saved['id'], enabled=saved['name'] in ('CISC 220', 'CISC 235'))
    service = Service(store)
    service.collector.collect = AsyncMock(return_value=(0, []))
    asyncio.run(service.run(None, 'sync', 'schedule'))
    assert {call.args[0]['name'] for call in service.collector.collect.await_args_list} == {'CISC 220', 'CISC 235'}
    assert inventory(path) == old


def test_initial_install_interruption_commits_on_recovery(prepared, monkeypatch):
    store, c, current = prepared
    import onq.current_bundles as module
    replace = module.os.replace
    def interrupted(src, dst):
        result = replace(src, dst)
        if str(src).endswith('prepared'): raise KeyboardInterrupt()
        return result
    monkeypatch.setattr(module.os, 'replace', interrupted)
    with pytest.raises(KeyboardInterrupt): current.refresh_course(c)
    monkeypatch.setattr(module.os, 'replace', replace)
    assert CurrentBundles(Store(store.state)).reconcile() == []
    assert inventory(current.folder(c)) == {f['upload_name']: f['hash'] for f in HarnessJobs(store).list()[0]['files']}


def test_existing_user_filename_collision_is_preserved(prepared):
    store, c, current = prepared
    job = HarnessJobs(store).enqueue(c)
    path = current.folder(c)
    path.mkdir(parents=True)
    file = path/job['files'][0]['upload_name']
    file.write_text('personal')
    with pytest.raises(ValueError, match='unrelated'): current.refresh_course(c)
    assert file.read_text() == 'personal'


def test_directory_links_are_rejected(prepared, tmp_path):
    store, c, current = prepared
    target = current.folder(c)
    target.parent.mkdir()
    external = tmp_path/'external'
    external.mkdir()
    try:
        target.symlink_to(external, target_is_directory=True)
    except OSError:
        pytest.skip('Creating directory symlinks is unavailable')
    with pytest.raises(ValueError, match='links'): current.refresh_course(c)
    assert list(external.iterdir()) == []


def test_no_destination_restart_does_not_duplicate_snapshot(prepared):
    store, c, current = prepared
    c['project'] = ''
    store.save_course(c)
    current.refresh_course(c)
    snapshots = list((store.root/'Harness Queue'/c['id']).iterdir())
    assert CurrentBundles(Store(store.state)).reconcile() == []
    assert list((store.root/'Harness Queue'/c['id']).iterdir()) == snapshots


def test_interruption_before_preparation_recovers_previous_view(prepared, monkeypatch):
    store, c, current = prepared
    path = current.refresh_course(c)
    old = inventory(path)
    build(store, c, refresh=True)
    write = current.write
    def interrupted(path, value):
        write(path, value)
        if path.name == 'pending.json': raise KeyboardInterrupt()
    monkeypatch.setattr(current, 'write', interrupted)
    with pytest.raises(KeyboardInterrupt): current.refresh_course(c)
    restarted = CurrentBundles(Store(store.state))
    restarted.recover(c)
    assert inventory(path) == old
    restarted.refresh_course(c)
    assert inventory(path) != old
