"""Dedicated profiles, never the user's everyday Chrome profile."""
from playwright.async_api import async_playwright
import json
import os
import subprocess
import time
from urllib.parse import urlparse
from pathlib import Path

def chrome_executable():
    for root in (os.environ.get('PROGRAMFILES',''),os.environ.get('PROGRAMFILES(X86)',''),os.environ.get('LOCALAPPDATA','')):
        candidate=Path(root)/'Google'/'Chrome'/'Application'/'chrome.exe'
        if candidate.is_file(): return candidate
    raise ActionNeeded('Install Google Chrome to use dedicated sign-in windows.')

def manual_chrome_command(profile,url):
    return [str(chrome_executable()),'--user-data-dir='+str(profile),'--new-window',url]

class SignInNeeded(Exception): pass
class ActionNeeded(Exception): pass

class SharedBrowserBlocker(ActionNeeded):
    """User action in dedicated Chrome is needed before other projects can proceed."""


class Browsers:
    def __init__(self,store):
        self.store=store; self.pw=None; self.contexts={}; self.manual={}

    async def context(self,service,visible=False):
        manual=self.manual.get(service)
        if manual and manual.poll() is None:
            raise SharedBrowserBlocker('Finish sign-in in the normal Chrome window, close that dedicated window, then retry.')
        if self.pw is None: self.pw=await async_playwright().start()
        existing=self.contexts.get(service)
        if existing:
            try:
                if existing.pages and existing.browser and existing.browser.is_connected(): return existing
            except Exception: pass
            self.contexts.pop(service,None)
        # Headed profiles support interactive 2FA and persist sessions between runs.
        try:
            ctx=await self.pw.chromium.launch_persistent_context(
                str(self.store.state/'profiles'/('chrome-'+service)),channel='chrome',headless=False,
                accept_downloads=True, chromium_sandbox=True, viewport={'width':1280,'height':860},
                args=['--no-first-run'])
        except Exception as exc:
            raise SharedBrowserBlocker('Chrome could not open the dedicated profile. Close its other dedicated sign-in windows and retry. Your ordinary Chrome windows can stay open.') from exc
        self.contexts[service]=ctx
        session=self.store.state/'profiles'/('chrome-'+service+'.session')
        if session.exists() and os.name=='nt':
            try:
                import win32crypt
                saved=json.loads(win32crypt.CryptUnprotectData(session.read_bytes(),None,None,None,0)[1])
                present={(c['name'],c['domain'],c['path']) for c in await ctx.cookies()}
                await ctx.add_cookies([c for c in saved.get('cookies',[]) if (c['name'],c['domain'],c['path']) not in present and (c.get('expires', -1) == -1 or c.get('expires', 0) > time.time())])
            except Exception: pass # Sign-in is the recovery path for invalid/expired state.
        def forget_closed_context():
            if self.contexts.get(service) is ctx:
                self.contexts.pop(service,None)
        ctx.on('close',forget_closed_context)
        return ctx

    async def login(self,service,project_sources=None):
        if service in ('onq', 'chatgpt'):
            existing=self.manual.get(service)
            if existing and existing.poll() is None:
                raise ActionNeeded('The dedicated normal Chrome sign-in window is already open. Finish sign-in and close it before verifying.')
            ctx=self.contexts.get(service)
            if ctx: await ctx.close()
            profile=self.store.state/'profiles'/('chrome-'+service)
            profile.mkdir(parents=True,exist_ok=True)
            snapshot=self.store.state/'profiles'/('chrome-'+service+'.session')
            if snapshot.exists(): snapshot.replace(snapshot.with_suffix('.before-manual'))
            self.manual[service]=subprocess.Popen(manual_chrome_command(profile,project_sources or ('https://onq.queensu.ca/d2l/home' if service=='onq' else 'https://chatgpt.com/')),
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return
        ctx=await self.context(service,True)
        page=ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto('https://onq.queensu.ca/d2l/home' if service=='onq' else 'https://chatgpt.com/',wait_until='domcontentloaded')
        await page.bring_to_front()

    async def checkpoint(self, service):
        """Persist legitimate session cookies locally, encrypted for this Windows user."""
        ctx = self.contexts.get(service)
        if os.name != 'nt' or ctx is None:
            return
        import win32crypt
        saved = await ctx.storage_state()
        encrypted = win32crypt.CryptProtectData(json.dumps(saved).encode(), 'OnQ Agent session', None, None, None, 0)
        target = self.store.state/'profiles'/('chrome-'+service+'.session')
        temporary = target.with_suffix('.session.tmp')
        temporary.write_bytes(encrypted)
        temporary.replace(target)

    async def close(self):
        for service, ctx in list(self.contexts.items()):
            try:
                await self.checkpoint(service)
            except Exception:
                pass  # The persistent Chrome profile remains the primary session store.
            finally:
                try: await ctx.close()
                except Exception: pass
        if self.pw: await self.pw.stop()


async def check_challenge(page, service, title=None):
    title = (await page.title() if title is None else title).lower()
    if any(s in title for s in ('just a moment', 'verify you are human', 'security verification')) or await page.locator(
        'iframe[src*="challenges.cloudflare.com"], iframe[src*="recaptcha"], iframe[src*="hcaptcha"], #challenge-running'
    ).first.is_visible():
        raise SignInNeeded(f'{service} needs manual browser verification. Use Connect / dedicated Chrome, complete verification yourself, exit that dedicated sign-in window, then retry. Collection and staged files are preserved.')
    if await page.locator('input[autocomplete="one-time-code"], input[name="otc"], #idDiv_SAOTCAS_Title, #idDiv_SAOTCC_Title').first.is_visible():
        raise SignInNeeded(f'{service} needs manual MFA. Use Connect / dedicated Chrome, complete authentication yourself, exit that dedicated sign-in window, then retry.')


async def check_onq(page):
    await check_challenge(page, 'onQ')
    if urlparse(page.url).hostname != 'onq.queensu.ca' or '/d2l/' not in urlparse(page.url).path:
        raise SignInNeeded('Sign in to onQ in dedicated Chrome, exit that sign-in window, then retry.')
    if await page.locator('input[type=password]').count():
        raise SignInNeeded('onQ needs sign-in in dedicated Chrome.')
