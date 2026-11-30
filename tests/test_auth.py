from pathlib import Path
from onq.browser import manual_chrome_command

def test_normal_signin_uses_dedicated_chrome_without_automation(monkeypatch,tmp_path):
    monkeypatch.setattr('onq.browser.chrome_executable',lambda:Path('C:/Chrome/chrome.exe'))
    command=manual_chrome_command(tmp_path/'dedicated','https://chatgpt.com/')
    assert command[0].endswith('chrome.exe')
    assert '--user-data-dir='+str(tmp_path/'dedicated') in command
    assert command[-1]=='https://chatgpt.com/'
    assert not any('remote-debugging' in arg or 'disable' in arg or 'automation' in arg for arg in command)


def test_context_replaces_disconnected_browser_even_with_cached_pages(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    from onq.browser import Browsers

    manager = Browsers(SimpleNamespace(state=tmp_path))
    stale = Mock(pages=[object()])
    stale.browser.is_connected.return_value = False
    fresh = Mock(pages=[object()])
    manager.pw = Mock()
    manager.pw.chromium.launch_persistent_context = AsyncMock(return_value=fresh)
    manager.contexts['chatgpt'] = stale
    assert asyncio.run(manager.context('chatgpt')) is fresh
    manager.pw.chromium.launch_persistent_context.assert_awaited_once()


def test_late_close_event_does_not_discard_replacement_context(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock
    from onq.browser import Browsers

    manager = Browsers(SimpleNamespace(state=tmp_path))
    first = Mock(pages=[object()])
    manager.pw = Mock()
    manager.pw.chromium.launch_persistent_context = AsyncMock(return_value=first)
    asyncio.run(manager.context('chatgpt'))
    close_handler = first.on.call_args.args[1]
    replacement = object()
    manager.contexts['chatgpt'] = replacement
    close_handler()
    assert manager.contexts['chatgpt'] is replacement
