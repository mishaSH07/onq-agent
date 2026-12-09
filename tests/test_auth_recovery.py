import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from onq.browser import Browsers, SignInNeeded, check_onq


@pytest.mark.parametrize('title', ['Verify you are human', 'Just a moment...', 'Security verification'])
def test_onq_challenge_at_valid_url_stops(title):
    page = Mock(url='https://onq.queensu.ca/d2l/home')
    page.title = AsyncMock(return_value=title)
    page.locator.return_value.count = AsyncMock(return_value=0)
    page.locator.return_value.first.is_visible = AsyncMock(return_value=False)
    with pytest.raises(SignInNeeded, match='verification'):
        asyncio.run(check_onq(page))


def test_onq_manual_signin_uses_same_normal_persistent_profile(tmp_path, monkeypatch):
    manager = Browsers(SimpleNamespace(state=tmp_path))
    ctx = Mock(close=AsyncMock())
    manager.contexts['onq'] = ctx
    launch = Mock()
    monkeypatch.setattr('onq.browser.subprocess.Popen', launch)
    monkeypatch.setattr('onq.browser.chrome_executable', lambda: tmp_path/'chrome.exe')
    asyncio.run(manager.login('onq'))
    ctx.close.assert_awaited_once()
    assert '--user-data-dir='+str(tmp_path/'profiles'/'chrome-onq') in launch.call_args.args[0]


def test_snapshot_failure_still_closes_browser(tmp_path, monkeypatch):
    manager = Browsers(SimpleNamespace(state=tmp_path))
    ctx = Mock(close=AsyncMock())
    manager.contexts['onq'] = ctx
    manager.checkpoint = AsyncMock(side_effect=OSError('disk full'))
    asyncio.run(manager.close())
    ctx.close.assert_awaited_once()


@pytest.mark.parametrize('selector', ['input[autocomplete="one-time-code"]', '#idDiv_SAOTCAS_Title', 'iframe[src*="hcaptcha"]'])
def test_visible_mfa_or_captcha_stops_in_real_browser(tmp_path, selector):
    from onq.browser import check_challenge
    from playwright.async_api import async_playwright
    async def run():
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(str(tmp_path/'profile'), channel='chrome', headless=True)
            try:
                page = ctx.pages[0]
                html = ('<input autocomplete="one-time-code">' if selector.startswith('input') else
                        '<div id="idDiv_SAOTCAS_Title">Approve sign in request</div>' if selector.startswith('#') else
                        '<iframe src="https://hcaptcha.invalid/"></iframe>')
                await page.set_content(html)
                with pytest.raises(SignInNeeded): await check_challenge(page, 'onQ')
            finally: await ctx.close()
    asyncio.run(run())


def test_auth_persists_across_independent_processes(tmp_path):
    import os
    import subprocess
    import sys
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'<title>Fixture</title>')
        def log_message(self, *args): pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    script = r"""
import asyncio, sys
from pathlib import Path
from types import SimpleNamespace
from onq.browser import Browsers
async def run():
    manager = Browsers(SimpleNamespace(state=Path(sys.argv[1])))
    try:
        ctx = await manager.context('onq')
        page = ctx.pages[0]
        await page.goto(sys.argv[2])
        if sys.argv[3] == 'seed':
            await ctx.add_cookies([{'name':'fixture_session','value':'legitimate-fixture','url':sys.argv[2]}])
            await page.evaluate('localStorage.setItem("fixture", "retained")')
            await manager.checkpoint('onq')
        else:
            assert any(c['name']=='fixture_session' and c['value']=='legitimate-fixture' for c in await ctx.cookies())
            assert await page.evaluate('localStorage.getItem("fixture")') == 'retained'
    finally: await manager.close()
asyncio.run(run())
"""
    try:
        for phase in ('seed', 'verify', 'verify'):
            result = subprocess.run([sys.executable, '-c', script, str(tmp_path),
                                     f'http://127.0.0.1:{server.server_port}', phase],
                                    capture_output=True, text=True, timeout=60)
            assert result.returncode == 0, result.stderr
        if os.name == 'nt':
            snapshot = (tmp_path/'profiles'/'chrome-onq.session').read_bytes()
            assert b'legitimate-fixture' not in snapshot
    finally:
        server.shutdown()
        server.server_close()


def test_scheduled_auth_blocker_attempts_collection_once_and_notifies(tmp_path):
    from onq.store import Store
    from onq.service import Service
    store = Store(tmp_path/'state', tmp_path/'library')
    for c in store.courses(): store.update_course(c['id'], enabled=True)
    service = Service(store)
    service.collector.collect = AsyncMock(side_effect=SignInNeeded('Manual MFA required'))
    asyncio.run(service.run(None, 'sync', 'schedule'))
    assert service.collector.collect.await_count == 1
    assert service.scheduled_completion['manual_auth'] == 'Manual MFA required'
    assert not service.lock.locked()
    assert all(c['local_status'] == 'Sign-in needed' for c in store.courses())
    assert all(c['next_run'] for c in store.courses())


@pytest.mark.parametrize('html', ['<title>Verify you are human</title>', '<input autocomplete="one-time-code">', '<title>Sign in to your account</title>'])
@pytest.mark.parametrize('status', [200, 403])
def test_auth_html_is_never_archived(tmp_path, html, status):
    from onq.store import Store
    from onq.collector import Collector
    store = Store(tmp_path/'state', tmp_path/'library')
    collector = Collector(store, None)
    response = SimpleNamespace(status=status, headers={'content-type':'text/html'}, ok=status==200,
                               body=AsyncMock(return_value=html.encode()))
    collector.ctx = SimpleNamespace(request=SimpleNamespace(get=AsyncMock(return_value=response)))
    with pytest.raises(SignInNeeded):
        asyncio.run(collector.download(store.courses()[0], 'fixture', 'Lesson', 'https://onq.queensu.ca/content/lesson'))
    assert not store.rows('SELECT * FROM versions')


def test_collection_resumes_after_auth_without_duplicate_originals(tmp_path):
    from onq.store import Store
    from onq.service import Service
    store = Store(tmp_path/'state', tmp_path/'library')
    course = store.courses()[0]
    service = Service(store)
    attempts = 0
    async def collect(c):
        nonlocal attempts
        attempts += 1
        changed = store.ingest(c, 'fixture', 'Lesson', 'https://example.test/lesson', b'# retained', 'lesson.md')
        if attempts == 1: raise SignInNeeded('MFA required')
        return int(changed), []
    service.collector.collect = collect
    asyncio.run(service.run([course['id']], 'sync'))
    assert len(store.rows('SELECT * FROM versions')) == 1
    asyncio.run(service.run([course['id']], 'sync'))
    assert len(store.rows('SELECT * FROM versions')) == 1
    assert store.course(course['id'])['local_status'] == 'Up to date'
