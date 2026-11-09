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

def test_queue_stages_compact_sources_without_changing_local_release(prepared):
    from io import BytesIO
    from pypdf import PdfReader, PdfWriter
    import json

    store, c, h = prepared
    for category, width in [('lectures', 100), ('course-info', 200),
                            ('assignments', 300), ('practice-tests', 400), ('solutions', 500)]:
        stream = BytesIO()
        with PdfWriter() as writer:
            writer.add_blank_page(width=width, height=200)
            writer.write(stream)
        store.ingest(c, category, category, 'https://example.test/'+category,
                     stream.getvalue(), category+'.pdf', category)
    release, _ = build(store, c)
    manifest = json.loads(release['manifest'])
    job = h.enqueue(c)
    staged = {f['name']:store.root/job['path']/f['upload_name'] for f in job['files']}
    assert set(staged) == {'master.md','lectures-and-info.pdf','assignments-and-tests.pdf'}
    assert 'Content' in staged['master.md'].read_text(encoding='utf-8')
    assert 'lectures-and-info.pdf' in staged['master.md'].read_text(encoding='utf-8')
    assert [int(p.mediabox.width) for p in PdfReader(staged['lectures-and-info.pdf']).pages] == [200,100]
    assert [int(p.mediabox.width) for p in PdfReader(staged['assignments-and-tests.pdf']).pages] == [300,400,500]
    assert all(digest((store.root/release['path']/f['name']).read_bytes()) == f['hash']
               for f in manifest['files'])

def test_compact_pdf_splits_without_losing_pages():
    from io import BytesIO
    from pypdf import PdfReader, PdfWriter
    from onq.compact_sources import pdf_parts

    volumes = []
    for n in range(4):
        stream = BytesIO()
        with PdfWriter() as writer:
            writer.add_blank_page(width=100+n, height=200)
            writer.write(stream)
        volumes.append((f'lectures-{n}.pdf', stream.getvalue()))
    _, single, _ = pdf_parts('lectures', volumes[:2], 10000)[0]
    result = pdf_parts('lectures', volumes, len(single))
    assert [name for name, _, _ in result] == ['lectures-01.pdf', 'lectures-02.pdf']
    assert [int(page.mediabox.width) for _, data, _ in result
            for page in PdfReader(BytesIO(data)).pages] == [100,101,102,103]
    with pytest.raises(ValueError, match='four Sources'):
        pdf_parts('lectures', volumes*2, len(single))

def test_replacement_plan_requires_exact_project_and_intact_snapshot(prepared):
    store, course, harness = prepared
    job = harness.enqueue(course)
    limits = {'max_files':4,'max_file_bytes':1048576,'available_bytes':1048576}
    assert harness.plan(job['id'],course,job['project'],[],{},limits)['upload'] == job['files']
    with pytest.raises(ValueError,match='exact saved project'):
        harness.plan(job['id'],course,'https://chatgpt.com/g/g-p-other/project',[],{},limits)
    path = store.root/job['path']/job['files'][0]['upload_name']
    path.write_bytes(b'damaged')
    with pytest.raises(ValueError,match='hash'):
        harness.plan(job['id'],course,job['project'],[],{},limits)
