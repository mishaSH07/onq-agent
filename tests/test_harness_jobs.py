import asyncio
import pytest
from onq.store import Store,digest
from onq.bundles import build
from onq.harness_jobs import HarnessJobs

@pytest.fixture
def prepared(tmp_path):
    store=Store(tmp_path/'state',tmp_path/'library');c=store.courses()[0]
    store.ingest(c,'one','Lecture','https://example.test/one',b'# Content','lesson.md','lectures');build(store,c)
    return store,c,HarnessJobs(store)

def test_repeated_enqueue_is_durable_and_does_not_duplicate(prepared):
    store,c,h=prepared;first=h.enqueue(c,'manual');second=h.enqueue(c,'schedule')
    assert first['id']==second['id']
    assert first['status']=='waiting-configuration'
    assert len(h.list())==1
    assert not store.setting('cloud_verified')
    assert all(digest((store.root/first['path']/f['upload_name']).read_bytes())==f['hash'] for f in first['files'])

def test_revised_release_supersedes_only_unstarted_jobs(prepared):
    store,c,h=prepared;old=h.enqueue(c,'manual')
    store.ingest(c,'one','Lecture','https://example.test/one',b'# Revision','lesson.md','lectures');build(store,c)
    new=h.enqueue(c,'schedule')
    assert new['id']!=old['id']
    assert h.get(old['id'])['status']=='superseded'
    assert h.get(new['id'])['status']=='waiting-configuration'
    assert h.get(old['id'])['files']

def test_destination_change_keeps_jobs_scoped(prepared):
    store,c,h=prepared;old=h.enqueue(c,'manual')
    c['project']='https://chatgpt.com/g/g-p-other/project'
    new=h.enqueue(c,'manual')
    assert new['project']!=old['project']
    assert h.get(old['id'])['status']=='superseded'

def test_modified_bundle_never_becomes_executable_job(prepared):
    store,c,h=prepared;release=store.latest(c['id'])
    import json
    f=json.loads(release['manifest'])['files'][0]
    (store.root/release['path']/f['name']).write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash'):h.enqueue(c,'manual')
    assert h.list()==[]

def test_manual_and_scheduled_sync_enqueue_same_durable_job(prepared):
    store,c,h=prepared
    from onq.service import Service
    service=Service(store)
    async def collected(course):return 0,[]
    service.collector.collect=collected
    asyncio.run(service.run([c['id']],'sync'))
    assert len(h.list())==1
    asyncio.run(service.run([c['id']],'sync'))
    assert len(h.list())==1
    assert h.list()[0]['status']=='waiting-configuration'


def test_tampered_snapshot_and_stale_destination_fail_preflight(prepared):
    store,c,h=prepared;job=h.enqueue(c)
    assert h.validate(job['id'],c)['id']==job['id']
    f=job['files'][0];(store.root/job['path']/f['upload_name']).write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash'):h.validate(job['id'],c)
    c['project']='https://chatgpt.com/g/g-p-elsewhere/project'
    with pytest.raises(ValueError,match='destination'):h.validate(job['id'],c)


def test_concurrent_enqueue_creates_one_snapshot(prepared):
    from concurrent.futures import ThreadPoolExecutor
    store,c,h=prepared
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=list(pool.map(lambda _:h.enqueue(c),range(3)))
    assert len({j['id'] for j in jobs})==1
    assert len(h.list())==1


def test_scheduled_trigger_preserved(prepared):
    store,c,h=prepared
    from onq.service import Service
    service=Service(store)
    async def collected(course):return 0,[]
    service.collector.collect=collected
    asyncio.run(service.run([c['id']],'sync',trigger='schedule'))
    assert h.list()[0]['trigger']=='schedule'


def test_reenqueue_repairs_corrupt_snapshot_without_overwriting_it(prepared):
    store,c,h=prepared;old=h.enqueue(c);f=old['files'][0]
    damaged=store.root/old['path']/f['upload_name'];damaged.write_bytes(b'altered')
    repaired=h.enqueue(c)
    assert repaired['id']==old['id'] and repaired['path']!=old['path']
    assert repaired['previous_paths']==[old['path']]
    assert damaged.read_bytes()==b'altered'
    assert h.validate(repaired['id'],c)
    assert len(h.list())==1
