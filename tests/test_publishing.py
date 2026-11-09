from onq.publisher import browser_verification_title

def test_recognizes_observed_browser_verification_without_claiming_project_access():
    assert browser_verification_title('Just a moment...')
    assert browser_verification_title('Verify you are human')
    assert not browser_verification_title('ChatGPT - CISC 204')
    assert not browser_verification_title('ChatGPT')

def test_inline_sources_probe_opens_exact_project_without_clicking():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    from onq.publisher import Publisher

    project = 'https://chatgpt.com/g/g-p-example/project'
    sources = project + '?tab=sources'
    marker = Mock(count=AsyncMock(return_value=1), wait_for=AsyncMock())
    page = Mock(url=sources, goto=AsyncMock(), title=AsyncMock(return_value='ChatGPT'))
    page.get_by_role.side_effect = lambda role, name, exact: (
        marker if name == 'Add sources' else Mock(count=AsyncMock(return_value=0))
    )
    browsers = SimpleNamespace(context=AsyncMock(return_value=SimpleNamespace(pages=[page])))
    publisher = Publisher(None, browsers)
    assert asyncio.run(publisher.open_sources(project)) is page
    page.goto.assert_awaited_once_with(sources, wait_until='domcontentloaded', timeout=30000)
    marker.click.assert_not_called()


def test_inline_sources_probe_rejects_different_project():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    import pytest
    from onq.browser import ActionNeeded
    from onq.publisher import Publisher

    page = Mock(url='https://chatgpt.com/g/g-p-other/project?tab=sources',
                goto=AsyncMock(), title=AsyncMock(return_value='ChatGPT'))
    page.get_by_role.return_value.count = AsyncMock(return_value=0)
    browsers = SimpleNamespace(context=AsyncMock(return_value=SimpleNamespace(pages=[page])))
    with pytest.raises(ActionNeeded, match='destination'):
        asyncio.run(Publisher(None, browsers).open_sources('https://chatgpt.com/g/g-p-example/project'))

def test_replacement_preflight_reserves_capacity_and_only_removes_verified_sources():
    import pytest
    from onq.browser import ActionNeeded
    from onq.publisher import plan_replacement

    remote = [{'id':'user-1','name':'original.pdf'},
              {'id':'managed-1','name':'old.pdf'},
              {'id':'managed-2','name':'same.md'}]
    owned = {'managed-1': {'name':'old.pdf','hash':'old'},
             'managed-2': {'name':'same.md','hash':'same'}}
    files = [{'upload_name':'new.pdf','hash':'new','size':20},
             {'upload_name':'same.md','hash':'same','size':5}]
    limits = {'max_files':3,'max_file_bytes':25,'available_bytes':20}
    assert plan_replacement(remote, owned, files, limits) == {
        'remove':[remote[1]], 'upload':[files[0]], 'preserve':[remote[0],remote[2]]
    }
    with pytest.raises(ActionNeeded, match='storage'):
        plan_replacement(remote, owned, files, {**limits,'available_bytes':19})
    with pytest.raises(ActionNeeded, match='capacity'):
        plan_replacement(remote, owned, files, {**limits,'available_bytes':None})
    with pytest.raises(ActionNeeded, match='file size'):
        plan_replacement(remote, owned, files, {**limits,'max_file_bytes':19})
    with pytest.raises(ActionNeeded, match='file count'):
        plan_replacement(remote, {'managed-2':owned['managed-2']}, files, limits)


def test_replacement_preflight_rejects_unowned_name_and_changed_identity():
    import pytest
    from onq.browser import ActionNeeded
    from onq.publisher import plan_replacement

    remote = [{'id':'user-1','name':'next.pdf'}]
    files = [{'upload_name':'next.pdf','hash':'next','size':1}]
    limits = {'max_files':4,'max_file_bytes':10,'available_bytes':10}
    with pytest.raises(ActionNeeded, match='ownership'):
        plan_replacement(remote, {}, files, limits)
    with pytest.raises(ActionNeeded, match='ownership'):
        plan_replacement(remote, {'user-1':{'name':'old.pdf','hash':'old'}}, files, limits)

def test_sources_inventory_reports_observed_names_and_rejects_duplicates():
    import asyncio
    from unittest.mock import AsyncMock, Mock
    import pytest
    from onq.browser import ActionNeeded
    from onq.publisher import Publisher

    project = 'https://chatgpt.com/g/g-p-example/project'
    actions = Mock(evaluate_all=AsyncMock(return_value=['Actions for original.pdf','Actions for pilot.txt']))
    page = Mock(url=project+'?tab=sources')
    page.get_by_role.return_value.filter.return_value.get_by_role.return_value = actions
    publisher = Publisher(None, None)
    publisher.open_sources = AsyncMock(return_value=page)
    assert asyncio.run(publisher.inspect_sources(project)) == ['original.pdf','pilot.txt']
    actions.evaluate_all.return_value=['Actions for pilot.txt','Actions for pilot.txt']
    with pytest.raises(ActionNeeded, match='ambiguous'):
        asyncio.run(publisher.inspect_sources(project))
