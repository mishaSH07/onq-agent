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

def test_successful_sync_refreshes_bundle_names_without_changing_originals(prepared):
    store,c,h=prepared
    from onq.service import Service
    service=Service(store)
    async def collected(course):return 0,[]
    service.collector.collect=collected
    asyncio.run(service.run([c['id']],'sync'))
    assert len(h.list())==1
    first=h.list()[0]
    versions=store.rows('SELECT * FROM versions')
    asyncio.run(service.run([c['id']],'sync'))
    assert len(h.list())==2
    assert h.list()[0]['status']=='waiting-configuration'
    assert h.list()[0]['release']!=first['release']
    assert h.list()[0]['files'][0]['upload_name']!=first['files'][0]['upload_name']
    assert store.rows('SELECT * FROM versions')==versions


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

def test_interrupted_source_upload_reconciles_bytes_without_reupload_or_ownership(prepared):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded

    store, course, harness = prepared
    job = harness.enqueue(course)
    file = job['files'][0]
    name = file['upload_name']
    browser = Mock(inspect_sources=AsyncMock(return_value=[]),
                   upload_source=AsyncMock(side_effect=ActionNeeded('timed out')),
                   verify_source=AsyncMock())
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    with pytest.raises(ActionNeeded,match='timed out'):
        asyncio.run(harness.upload_staged(job['id'],course,name,browser,limits))
    restarted = HarnessJobs(Store(store.state,store.root))
    with pytest.raises(ActionNeeded,match='outcome'):
        asyncio.run(restarted.upload_staged(job['id'],course,name,browser,limits))
    browser.inspect_sources.return_value=[name]
    assert asyncio.run(restarted.upload_staged(job['id'],course,name,browser,limits)) == 'reconciled'
    browser.upload_source.assert_awaited_once()
    browser.verify_source.assert_awaited_once_with(job['project'],name,file['hash'],file['size'])
    assert not store.setting('cloud_verified')
    assert store.latest(course['id'])['cloud_status']=='pending'


def test_source_upload_never_adopts_preexisting_name(prepared):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded

    store, course, harness = prepared
    job = harness.enqueue(course)
    name = job['files'][0]['upload_name']
    browser = Mock(inspect_sources=AsyncMock(return_value=[name]),upload_source=AsyncMock())
    with pytest.raises(ActionNeeded,match='already exists'):
        asyncio.run(harness.upload_staged(job['id'],course,name,browser,{}))
    browser.upload_source.assert_not_awaited()
    assert store.rows('SELECT * FROM source_uploads') == []

def test_successful_source_upload_records_backup_and_reuses_owned_file(prepared):
    from unittest.mock import AsyncMock, Mock

    store, course, harness = prepared
    job = harness.enqueue(course)
    file = job['files'][0]
    name = file['upload_name']
    browser = Mock(inspect_sources=AsyncMock(side_effect=[[],[name]]),
                   upload_source=AsyncMock(),verify_source=AsyncMock())
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    assert asyncio.run(harness.upload_staged(job['id'],course,name,browser,limits)) == 'owned'
    assert asyncio.run(harness.upload_staged(job['id'],course,name,browser,limits)) == 'owned'
    row, = store.rows('SELECT * FROM source_uploads')
    assert (row['project'],row['job'],row['status']) == (job['project'],job['id'],'owned')
    assert digest((store.root/row['backup']).read_bytes()) == file['hash']
    browser.upload_source.assert_awaited_once()
    browser.verify_source.assert_awaited_once()

def test_removal_requires_owned_obsolete_file_intact_backup_and_observed_completion(prepared):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded

    store, course, harness = prepared
    original_job = harness.enqueue(course)
    file = original_job['files'][0]
    name = file['upload_name']
    browser = Mock(inspect_sources=AsyncMock(return_value=[]),
                   upload_source=AsyncMock(),remove_source=AsyncMock())
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    asyncio.run(harness.upload_staged(original_job['id'],course,name,browser,limits))
    with pytest.raises(ActionNeeded,match='obsolete'):
        asyncio.run(harness.remove_staged(original_job['id'],course,name,browser,limits))
    store.ingest(course,'one','Lecture','https://example.test/one',b'# New content','lesson.md','lectures')
    build(store,course)
    replacement = harness.enqueue(course)
    browser.inspect_sources.return_value=['original.pdf',name]
    backup = store.root/original_job['path']/name
    contents = backup.read_bytes()
    backup.write_bytes(b'bad')
    with pytest.raises(ActionNeeded,match='backup'):
        asyncio.run(harness.remove_staged(replacement['id'],course,name,browser,limits))
    browser.remove_source.assert_not_awaited()
    backup.write_bytes(contents)

    browser.remove_source.side_effect=ActionNeeded('outcome uncertain')
    with pytest.raises(ActionNeeded,match='uncertain'):
        asyncio.run(harness.remove_staged(replacement['id'],course,name,browser,limits))
    assert store.rows('SELECT status FROM source_uploads') == [{'status':'removing'}]
    with pytest.raises(ActionNeeded,match='ownership'):
        asyncio.run(harness.remove_staged(replacement['id'],course,name,browser,limits))
    browser.remove_source.assert_awaited_once()

def test_readback_failure_before_removal_keeps_owned_journal(prepared):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded
    from onq.publisher import Publisher, SourceReadbackTimeout

    store, course, harness = prepared
    original = harness.enqueue(course)
    name = original['files'][0]['upload_name']
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    browser = Mock(inspect_sources=AsyncMock(return_value=[]), upload_source=AsyncMock())
    asyncio.run(harness.upload_staged(original['id'],course,name,browser,limits))
    store.ingest(course,'one','Lecture','https://example.test/one',b'# Revised','lesson.md','lectures')
    build(store,course)
    replacement = harness.enqueue(course)
    publisher = Publisher(store, None)
    publisher.inspect_sources = AsyncMock(return_value=[name])
    publisher.verify_source = AsyncMock(side_effect=SourceReadbackTimeout('download timed out'))
    publisher.source_action = AsyncMock()
    with pytest.raises(ActionNeeded, match='download timed out'):
        asyncio.run(harness.remove_staged(replacement['id'],course,name,publisher,limits))
    publisher.source_action.assert_not_awaited()
    assert store.rows('SELECT status FROM source_uploads') == [{'status':'owned'}]


@pytest.mark.parametrize('interrupted',[False,True])
def test_removal_recovery_restores_backup_after_restart_and_refuses_duplicate(prepared,interrupted):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded

    store, course, harness = prepared
    original = harness.enqueue(course)
    name = original['files'][0]['upload_name']
    browser = Mock(inspect_sources=AsyncMock(return_value=['original.pdf']),
                   upload_source=AsyncMock(),remove_source=AsyncMock(),verify_source=AsyncMock())
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    asyncio.run(harness.upload_staged(original['id'],course,name,browser,limits))
    store.ingest(course,'one','Lecture','https://example.test/one',b'# Replacement','lesson.md','lectures')
    build(store,course)
    replacement = harness.enqueue(course)
    browser.inspect_sources.return_value=['original.pdf',name]
    asyncio.run(harness.remove_staged(replacement['id'],course,name,browser,limits))
    restarted = HarnessJobs(Store(store.state,store.root))
    browser.inspect_sources.return_value=['original.pdf','unexpected.pdf']
    with pytest.raises(ActionNeeded,match='inventory'):
        asyncio.run(restarted.restore_staged(replacement['id'],course,name,browser,limits))
    browser.inspect_sources.return_value=['original.pdf']
    if interrupted:
        browser.upload_source.side_effect=ActionNeeded('restore timed out')
        with pytest.raises(ActionNeeded,match='timed out'):
            asyncio.run(restarted.restore_staged(replacement['id'],course,name,browser,limits))
        with pytest.raises(ActionNeeded,match='outcome'):
            asyncio.run(restarted.restore_staged(replacement['id'],course,name,browser,limits))
    else:
        assert asyncio.run(restarted.restore_staged(replacement['id'],course,name,browser,limits)) == 'owned'
    assert browser.upload_source.await_count == 2
    assert browser.upload_source.await_args.args[1] == store.root/original['path']/name
    browser.inspect_sources.return_value=['original.pdf',name]
    expected = 'reconciled' if interrupted else 'owned'
    assert asyncio.run(restarted.restore_staged(replacement['id'],course,name,browser,limits)) == expected
    assert browser.upload_source.await_count == 2
    assert store.latest(course['id'])['cloud_status']=='pending'


def test_reviewed_removal_retry_requires_unchanged_inventory_bytes_and_operation(prepared):
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded
    store,course,harness=prepared
    original=harness.enqueue(course);name=original['files'][0]['upload_name']
    limits={'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    browser=Mock(inspect_sources=AsyncMock(return_value=[]), upload_source=AsyncMock(),
                 remove_source=AsyncMock(side_effect=ActionNeeded('uncertain')),verify_source=AsyncMock())
    asyncio.run(harness.upload_staged(original['id'],course,name,browser,limits))
    store.ingest(course,'one','Lecture','https://example.test/one',b'revised','lesson.md','lectures')
    build(store,course);job=harness.enqueue(course)
    browser.inspect_sources.return_value=[name]
    with pytest.raises(ActionNeeded):
        asyncio.run(harness.remove_staged(job['id'],course,name,browser,limits))
    pending=harness.pending_removal(job)
    approval=asyncio.run(harness.review_removal(job['id'],course,browser,pending))
    assert store.rows('SELECT status FROM source_uploads')==[{'status':'removing'}]
    browser.inspect_sources.return_value=[name,'unrelated.pdf']
    with pytest.raises(ActionNeeded,match='inventory'):
        asyncio.run(harness.confirm_removal_review(job['id'],course,browser,approval))
    browser.inspect_sources.return_value=[name]
    browser.verify_source.side_effect=ActionNeeded('bytes differ')
    with pytest.raises(ActionNeeded,match='bytes differ'):
        asyncio.run(harness.confirm_removal_review(job['id'],course,browser,approval))
    browser.verify_source.side_effect=None
    with pytest.raises(ActionNeeded,match='changed'):
        asyncio.run(harness.confirm_removal_review(job['id'],course,browser,{**approval,'operation':'wrong'}))
    # A restored app-owned sibling may appear after the interrupted baseline.
    # Its backup and remote bytes must be checked, and the exact expanded
    # inventory must receive a fresh review before confirmation.
    prior=store.rows('SELECT * FROM source_uploads')[0]
    backup=store.root/prior['backup']
    restored=backup.with_name('restored.pdf')
    restored.write_bytes(backup.read_bytes())
    store.execute('INSERT INTO source_uploads VALUES (?,?,?,?,?,?,?,?,?)',
                  (prior['project'],'restored.pdf',course['id'],prior['job'],prior['hash'],
                   prior['size'],str(restored.relative_to(store.root)),'owned',prior['updated']))
    browser.inspect_sources.return_value=[name,'restored.pdf']
    with pytest.raises(ActionNeeded,match='inventory'):
        asyncio.run(harness.confirm_removal_review(job['id'],course,browser,approval))
    restored.write_bytes(b'tampered')
    with pytest.raises(ActionNeeded,match='backup'):
        asyncio.run(harness.review_removal(job['id'],course,browser,pending))
    restored.write_bytes(backup.read_bytes())
    async def check_sibling(project,source,sha,size):
        if source=='restored.pdf':raise ActionNeeded('sibling bytes differ')
    browser.verify_source.side_effect=check_sibling
    with pytest.raises(ActionNeeded,match='sibling bytes differ'):
        asyncio.run(harness.review_removal(job['id'],course,browser,pending))
    browser.verify_source.side_effect=None
    approval=asyncio.run(harness.review_removal(job['id'],course,browser,pending))
    assert set(approval['inventory'])=={name,'restored.pdf'}
    browser.verify_source.assert_awaited_with(job['project'],'restored.pdf',prior['hash'],prior['size'])
    asyncio.run(harness.confirm_removal_review(job['id'],course,browser,approval))
    assert all(row['status']=='owned' for row in store.rows('SELECT status FROM source_uploads'))
    assert store.rows('SELECT * FROM source_removals')
    assert store.rows("SELECT key FROM settings WHERE key LIKE 'removal_review_%'")
    browser.remove_source.assert_awaited_once()
    assert harness.pending_removal(job) is None

@pytest.mark.parametrize('fail',[False,True])
def test_release_executor_replaces_or_restores_verified_sources(prepared,fail):
    from onq.browser import ActionNeeded
    from onq.publisher import UploadNotSubmitted

    store, course, harness = prepared
    original = harness.enqueue(course)
    old = original['files'][0]['upload_name']
    sources = {'unrelated.pdf'}
    events = []

    class Browser:
        async def inspect_sources(self, project):
            return sorted(sources)
        async def verify_source(self, project, name, expected_hash, expected_size):
            assert name in sources
        async def upload_source(self, project, path, expected_hash, expected_size, limits):
            events.append(('upload',path.name))
            if fail and path.name == new:
                raise UploadNotSubmitted('chooser did not open')
            sources.add(path.name)
        async def remove_source(self, project, name, expected_hash, expected_size, before):
            assert set(before)==sources
            events.append(('remove',name))
            sources.remove(name)

    browser = Browser()
    limits = {'max_files':4,'max_file_bytes':100000,'available_bytes':100000}
    new = None
    asyncio.run(harness.upload_staged(original['id'],course,old,browser,limits))
    store.ingest(course,'one','Lecture','https://example.test/one',b'# Replacement','lesson.md','lectures')
    build(store,course)
    replacement = harness.enqueue(course)
    new = replacement['files'][0]['upload_name']
    if fail:
        with pytest.raises(ActionNeeded,match='chooser'):
            asyncio.run(harness.publish_release(replacement['id'],course,browser,limits))
        assert sources == {'unrelated.pdf',old}
        assert events[-3:] == [('remove',old),('upload',new),('upload',old)]
        assert store.latest(course['id'])['cloud_status']=='pending'
    else:
        asyncio.run(harness.publish_release(replacement['id'],course,browser,limits))
        assert sources == {'unrelated.pdf',new}
        assert events[-2:] == [('remove',old),('upload',new)]
        assert store.latest(course['id'])['cloud_status']=='verified'
    assert not store.setting('cloud_verified')

def test_worker_publish_requires_exact_project_pilot_record(prepared,monkeypatch):
    from unittest.mock import AsyncMock
    from onq.service import Service

    store, course, harness = prepared
    service = Service(store)
    limits = {'max_files':4,'max_file_bytes':1024,'available_bytes':1024}
    service.publisher.source_limits = AsyncMock(return_value=limits)
    execute = AsyncMock(return_value=2)
    monkeypatch.setattr(HarnessJobs,'publish_release',execute)
    store.set_setting('publishing_verified_projects',{course['id']:'https://chatgpt.com/g/g-p-other/project'})
    asyncio.run(service.run([course['id']],'publish'))
    execute.assert_not_awaited()
    store.set_setting('publishing_verified_projects',{course['id']:course['project']})
    asyncio.run(service.run([course['id']],'publish'))
    execute.assert_awaited_once()
    assert store.course(course['id'])['cloud_status']=='Verified'
    assert not store.setting('cloud_verified')

@pytest.mark.parametrize('review_pending,restore_interrupted', [(False,False),(True,False),(False,True)])
def test_scoped_pilot_proves_rollback_and_replacement_without_enabling_production(prepared,review_pending,restore_interrupted):
    from onq.browser import ActionNeeded
    from onq.publishing_pilot import pilot_upload_status, review_pilot_upload, run_pilot

    store, course, _ = prepared
    originals = {'assignments.pdf','cisc204master.md','lecturesandinfo.pdf'}
    sources = set(originals)
    actions = []
    interrupted = []

    class Browser:
        async def inspect_sources(self, project):
            assert project == course['project']
            return sorted(sources)
        async def source_limits(self, max_bytes):
            return {'max_files':4,'max_file_bytes':max_bytes,'available_bytes':100000}
        async def verify_source(self, project, name, expected_hash, expected_size):
            assert name in sources
        async def upload_source(self, project, path, expected_hash, expected_size, limits):
            assert path.name.startswith('onqa-pilot')
            if review_pending and not interrupted:
                interrupted.append(path.name)
                raise ActionNeeded('upload outcome uncertain')
            sources.add(path.name)
            actions.append(('upload',path.name))
            if restore_interrupted and len(actions)==3:
                raise ActionNeeded('restore verification interrupted')
        async def remove_source(self, project, name, expected_hash, expected_size, before):
            assert name.startswith('onqa-pilot') and set(before)==sources
            sources.remove(name)
            actions.append(('remove',name))

    browser = Browser()
    if review_pending:
        with pytest.raises(ActionNeeded, match='uncertain'):
            asyncio.run(run_pilot(store,course,browser))
        pending, = interrupted
        assert pilot_upload_status(store) == {'name':pending,'status':'pending'}
        sources.add('unexpected.pdf')
        with pytest.raises(ActionNeeded, match='inventory'):
            asyncio.run(review_pilot_upload(store,course,browser,pending))
        sources.remove('unexpected.pdf')
        sources.add(pending)
        assert asyncio.run(review_pilot_upload(store,course,browser,pending)) == 'reconciled'
        assert pilot_upload_status(store) == {'name':pending,'status':'reconciled'}
        with pytest.raises(ActionNeeded, match='ownership'):
            asyncio.run(run_pilot(store,course,browser))
        sources.remove(pending)
        assert asyncio.run(review_pilot_upload(store,course,browser,pending)) == 'absent-reviewed'
        assert pilot_upload_status(store) == {'name':pending,'status':'absent-reviewed'}
    if restore_interrupted:
        with pytest.raises(ActionNeeded, match='restore verification interrupted'):
            asyncio.run(run_pilot(store,course,browser))
        marked, = sources - originals
        assert pilot_upload_status(store) == {'name':marked,'status':'restoring'}
        assert asyncio.run(review_pilot_upload(store,course,browser,marked)) == 'reconciled'
        assert pilot_upload_status(store) == {'name':marked,'status':'reconciled'}
        with pytest.raises(ActionNeeded, match='Remove only'):
            asyncio.run(review_pilot_upload(store,course,browser,marked))
        sources.remove(marked)
        assert asyncio.run(review_pilot_upload(store,course,browser,marked)) == 'restart-ready'
        assert pilot_upload_status(store) is None
        assert len(actions)==3
        assert store.setting('publishing_verified_projects') is None
        return
    result = asyncio.run(run_pilot(store,course,browser))
    assert result == 4
    assert originals < sources
    assert [kind for kind,_ in actions] == ['upload','remove','upload','remove','upload']
    assert actions[0] == actions[2]
    assert actions[-1][1] != actions[0][1]
    assert store.setting('publishing_verified_projects') is None
    assert store.rows('SELECT * FROM source_uploads') == []
    assert asyncio.run(run_pilot(store,course,browser)) == 4
    assert len(actions)==5

def test_automatic_publish_runs_only_after_successful_sync_with_exact_opt_in(prepared):
    from unittest.mock import AsyncMock
    from onq.service import Service

    store, course, _ = prepared
    service = Service(store)
    service.collector.collect = AsyncMock(return_value=(0,[]))
    service.publish_job = AsyncMock(return_value=3)
    store.set_setting('publishing_verified_projects',{course['id']:course['project']})
    asyncio.run(service.run([course['id']],'sync','schedule'))
    service.publish_job.assert_not_awaited()
    store.update_course(course['id'],auto_publish_project=course['project'])
    asyncio.run(service.run([course['id']],'sync','schedule'))
    service.publish_job.assert_awaited_once()
    store.update_course(course['id'],project='https://chatgpt.com/g/g-p-other/project')
    asyncio.run(service.run([course['id']],'sync','schedule'))
    assert service.publish_job.await_count==1

def test_migration_review_verifies_exact_backups_and_never_mutates_sources(prepared):
    import json
    from unittest.mock import AsyncMock, Mock
    from onq.browser import ActionNeeded
    from onq.migration import review_migration

    store, course, harness = prepared
    job = harness.enqueue(course)
    backup_id = 'a'*32
    folder = store.root/'Cloud Source Backups'/course['id']/backup_id
    folder.mkdir(parents=True)
    backup = folder/'01.bin'
    backup.write_bytes(b'legacy bytes')
    manifest = {'project':job['project'],'files':[
        {'file':'01.bin','name':'legacy.pdf','size':12,'sha256':digest(b'legacy bytes')}
    ]}
    (folder/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    page = object()
    browser = Mock(open_sources=AsyncMock(return_value=page),
                   source_names=AsyncMock(return_value=['legacy.pdf']),
                   verify_source_on_page=AsyncMock(),confirm_source_inventory=AsyncMock(),
                   source_limits=AsyncMock(return_value={'max_files':4,'max_file_bytes':100000,'available_bytes':100000}))
    result = asyncio.run(review_migration(store,course,job['id'],backup_id,browser))
    assert result['existing']==['legacy.pdf'] and result['minimum_removals']==0
    browser.verify_source_on_page.assert_awaited_once_with(page,job['project'],'legacy.pdf',digest(b'legacy bytes'),12)
    backup.write_bytes(b'wrong bytes!')
    with pytest.raises(ActionNeeded,match='backup bytes'):
        asyncio.run(review_migration(store,course,job['id'],backup_id,browser))
    assert browser.verify_source_on_page.await_count==1
    assert not store.setting('cloud_verified')


@pytest.mark.parametrize('failure', [None, 'rollback', 'resume', 'readback'])
def test_approved_migration_keeps_original_backup_and_verifies_result(prepared, failure):
    from io import BytesIO
    import json
    from unittest.mock import AsyncMock, Mock
    from pypdf import PdfWriter
    from onq.browser import ActionNeeded
    from onq.migration import execute_migration
    from onq.publisher import UploadNotSubmitted
    from onq.service import Service

    store, course, harness = prepared
    with BytesIO() as pdf, PdfWriter() as writer:
        writer.add_blank_page(width=100, height=100)
        writer.write(pdf)
        store.ingest(course, 'pdf', 'Lecture PDF', 'https://example.test/pdf', pdf.getvalue(),
                     'lecture.pdf', 'lectures')
    build(store, course)
    job = harness.enqueue(course)
    backup_id = 'b' * 32
    folder = store.root / 'Cloud Source Backups' / course['id'] / backup_id
    folder.mkdir(parents=True)
    originals = {'old.pdf': b'original', 'old.md': b'old notes'}
    manifest = {'project': job['project'], 'files': []}
    for i, (name, content) in enumerate(originals.items()):
        filename = f'{i}.bin'
        (folder / filename).write_bytes(content)
        manifest['files'].append(dict(name=name, file=filename, size=len(content), sha256=digest(content)))
    (folder / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    remote = originals.copy()
    replacement = job['files'][1]['upload_name']

    async def verify(_project, name, sha, size):
        assert len(remote[name]) == size and digest(remote[name]) == sha

    async def verify_on_page(_page, project, name, sha, size):
        await verify(project, name, sha, size)

    async def inventory(_project, expected):
        assert set(remote) == set(expected)

    async def remove(project, name, sha, size, before):
        await inventory(project, before)
        await verify(project, name, sha, size)
        del remote[name]

    failed = False

    async def upload(_project, path, sha, size, _limits):
        nonlocal failed
        assert path.name not in remote
        if failure and not failed and path.name == replacement:
            failed = True
            if failure == 'rollback':
                raise UploadNotSubmitted('fixture rejected before submission')
            if failure == 'resume':
                raise ActionNeeded('fixture interrupted before persistence')
        content = path.read_bytes()
        assert len(content) == size and digest(content) == sha
        remote[path.name] = content
        if failure == 'readback' and path.name == replacement:
            raise ActionNeeded('fixture interrupted during readback')

    browser = Mock(open_sources=AsyncMock(), inspect_sources=AsyncMock(side_effect=lambda _: list(remote)),
                   source_names=AsyncMock(side_effect=lambda *_: list(remote)),
                   verify_source=AsyncMock(side_effect=verify),
                   verify_source_on_page=AsyncMock(side_effect=verify_on_page),
                   confirm_source_inventory=AsyncMock(side_effect=inventory),
                   source_limits=AsyncMock(return_value={'max_files': 4, 'max_file_bytes': 100000,
                                                         'available_bytes': 100000}),
                   remove_source=AsyncMock(side_effect=remove), upload_source=AsyncMock(side_effect=upload))
    with pytest.raises(ActionNeeded, match='exact Source names'):
        asyncio.run(execute_migration(store, course, job['id'], backup_id, job['release'], ['old.pdf'], browser))
    browser.remove_source.assert_not_awaited()
    browser.upload_source.assert_not_awaited()
    operation = execute_migration(store, course, job['id'], backup_id, job['release'], list(originals), browser)
    if failure == 'rollback':
        with pytest.raises(UploadNotSubmitted):
            asyncio.run(operation)
        assert remote == originals
        assert harness.get(job['id'])['status'] != 'verified'
        assert not Service(store).publishing_verified(course)
    else:
        if failure in ('resume', 'readback'):
            with pytest.raises(ActionNeeded, match='interrupted'):
                asyncio.run(operation)
            witnessed = replacement if failure == 'readback' else None
            assert set(remote) == {file['upload_name'] for file in job['files'][:2 if witnessed else 1]}
            operation = execute_migration(store, course, job['id'], backup_id, job['release'],
                                          list(originals), browser, witnessed_submission=witnessed)
        asyncio.run(operation)
        assert browser.remove_source.await_count == len(originals)
        assert set(remote) == {file['upload_name'] for file in job['files']}
        assert harness.get(job['id'])['status'] == 'verified'
        service = Service(store)
        assert service.publishing_verified(course)
        assert not service.automatic_publishing(course)
        other_project = next(c['project'] for c in store.courses() if c['id'] != course['id'])
        assert not service.publishing_verified({**course, 'project': other_project})
    for entry in manifest['files']:
        assert (folder / entry['file']).read_bytes() == originals[entry['name']]


def test_publish_names_stamp_all_sources_in_new_release_and_preserve_retry_names(prepared, monkeypatch):
    from onq import harness_jobs

    store, course, harness = prepared
    files = [('master.md', b'notes'), ('lectures-and-info.pdf', b'lecture')]
    monkeypatch.setattr(harness_jobs, 'compact_sources', lambda *args: files)
    store.execute('UPDATE releases SET created=? WHERE course=?',
                  ('2026-11-13T14:30:15.123456+00:00', course['id']))
    first = harness.enqueue(course)
    first_names = {file['name']: file['upload_name'] for file in first['files']}
    assert first_names == {
        'master.md': 'CISC204-11-13-2026-9.30AM-master.md',
        'lectures-and-info.pdf': 'CISC204-11-13-2026-9.30AM-lectures-and-info.pdf',
    }
    assert harness.enqueue(course)['files'] == first['files']
    store.execute("UPDATE harness_jobs SET status='verified' WHERE id=?", (first['id'],))

    files = [('master.md', b'revised notes'), ('lectures-and-info.pdf', b'lecture')]
    store.ingest(course, 'one', 'Lecture', 'https://example.test/one',
                 b'# Revision', 'lesson.md', 'lectures')
    build(store, course)
    store.execute('UPDATE releases SET created=? WHERE id=?',
                  ('2026-11-13T15:30:00.000001+00:00', store.latest(course['id'])['id']))
    next_job = harness.enqueue(course)
    next_names = {file['name']: file['upload_name'] for file in next_job['files']}
    assert next_names['lectures-and-info.pdf'] == 'CISC204-11-13-2026-10.30AM-lectures-and-info.pdf'
    assert next_names['master.md'] == 'CISC204-11-13-2026-10.30AM-master.md'

    # Repairing a damaged snapshot preserves the names already in its journal.
    (store.root / next_job['path'] / next_names['master.md']).unlink()
    assert harness.enqueue(course)['files'] == next_job['files']


@pytest.mark.parametrize('course_name,created,expected', [
    ('CISC 235', '2026-11-24T12:05:00+00:00', 'CISC235-11-24-2026-7.05AM-master.md'),
    ('ECON 212', '2026-07-24T23:05:00+00:00', 'ECON212-07-24-2026-7.05PM-master.md'),
    ('CISC 220', '2026-11-24T05:00:00+00:00', 'CISC220-11-24-2026-12.00AM-master.md'),
])
def test_publication_name_uses_course_and_toronto_time(prepared, monkeypatch, course_name, created, expected):
    from onq import harness_jobs

    store, course, harness = prepared
    course = {**course, 'name': course_name}
    store.save_course(course)
    monkeypatch.setattr(harness_jobs, 'compact_sources', lambda *args: [('master.md', b'notes')])
    store.execute('UPDATE releases SET created=? WHERE course=?', (created, course['id']))
    job = harness.enqueue(course)
    assert job['files'][0]['upload_name'] == expected


def test_publication_names_distinguish_revisions_in_the_same_minute(prepared, monkeypatch):
    from onq import harness_jobs

    store, course, harness = prepared
    files = [('master.md', b'first')]
    monkeypatch.setattr(harness_jobs, 'compact_sources', lambda *args: files)
    created = '2026-11-13T14:30:00+00:00'
    store.execute('UPDATE releases SET created=? WHERE course=?', (created, course['id']))
    first = harness.enqueue(course)
    store.execute("UPDATE harness_jobs SET status='verified' WHERE id=?", (first['id'],))
    files = [('master.md', b'second')]
    store.ingest(course, 'one', 'Lecture', 'https://example.test/one',
                 b'# Updated', 'lesson.md', 'lectures')
    release, _ = build(store, course)
    store.execute('UPDATE releases SET created=? WHERE id=?',
                  ('2026-11-13T14:30:01+00:00', release['id']))
    second = harness.enqueue(course)
    assert first['files'][0]['upload_name'] == 'CISC204-11-13-2026-9.30AM-master.md'
    assert second['files'][0]['upload_name'] == 'CISC204-11-13-2026-9.30AM-2-master.md'
    assert harness.enqueue(course)['files'] == second['files']


def test_scheduled_completion_reports_all_courses_and_manual_sync_does_not(prepared):
    from onq.service import Service

    store, course, _ = prepared
    service = Service(store)
    second = store.courses()[1]
    seen = []

    async def collected(current):
        assert service.scheduled_completion is None
        seen.append(current['id'])
        return 0, []

    service.collector.collect = collected
    asyncio.run(service.run([course['id']], 'sync'))
    assert service.scheduled_completion is None
    asyncio.run(service.run([course['id'], second['id']], 'sync', trigger='schedule'))
    completion = service.scheduled_completion
    assert seen == [course['id'], course['id'], second['id']]
    assert completion['id'] and completion['finished']
    assert completion['courses'] == 2


def test_original_filename_records_first_seen_time_and_retains_existing_path(prepared, monkeypatch):
    import re
    from onq import store as storage

    store, course, _ = prepared
    old = store.items(course['id'])[0]
    monkeypatch.setattr(storage, 'now', lambda: '2026-11-13T14:30:15.123456+00:00')
    assert not store.ingest(course, 'one', 'Lecture', 'https://example.test/one',
                            b'# Content', 'lesson.md', 'lectures')
    assert store.items(course['id'])[0]['path'] == old['path']
    assert store.ingest(course, 'one', 'Lecture', 'https://example.test/one',
                        b'# New revision', 'lesson.md', 'lectures')
    item = store.items(course['id'])[0]
    assert re.search(r'2026-11-13_09-30-15\.123456-0500-lesson\.md$', item['path'])
    assert (store.root / old['path']).read_bytes() == b'# Content'
    assert (store.root / item['path']).read_bytes() == b'# New revision'
