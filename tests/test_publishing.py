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
