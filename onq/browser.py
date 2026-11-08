"""Dedicated profiles, never the user's everyday Chrome profile."""
from playwright.async_api import async_playwright
import json
import os

class SignInNeeded(Exception): pass
class ActionNeeded(Exception): pass

class Browsers:
    def __init__(self,store):
        self.store=store; self.pw=None; self.contexts={}

    async def context(self,service,visible=False):
        if self.pw is None: self.pw=await async_playwright().start()
        existing=self.contexts.get(service)
        if existing:
            try:
                if existing.pages: return existing
            except Exception: pass
            self.contexts.pop(service,None)
        # Headed profiles support interactive 2FA and persist sessions between runs.
        ctx=await self.pw.chromium.launch_persistent_context(
            str(self.store.state/'profiles'/('chrome-'+service)),channel='chrome',headless=False,
            accept_downloads=True, chromium_sandbox=True, viewport={'width':1280,'height':860},
            args=['--no-first-run'])
        self.contexts[service]=ctx
        session=self.store.state/'profiles'/('chrome-'+service+'.session')
        if session.exists() and os.name=='nt':
            try:
                import win32crypt
                saved=json.loads(win32crypt.CryptUnprotectData(session.read_bytes(),None,None,None,0)[1])
                await ctx.add_cookies(saved.get('cookies',[]))
            except Exception: pass # Sign-in is the recovery path for invalid/expired state.
        ctx.on('close',lambda: self.contexts.pop(service,None))
        return ctx

    async def login(self,service):
        ctx=await self.context(service,True)
        page=ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto('https://onq.queensu.ca/d2l/home' if service=='onq' else 'https://chatgpt.com/',wait_until='domcontentloaded')
        await page.bring_to_front()

    async def close(self):
        for service,ctx in list(self.contexts.items()):
            try:
                if os.name=='nt':
                    import win32crypt
                    saved=await ctx.storage_state()
                    encrypted=win32crypt.CryptProtectData(json.dumps(saved).encode(),'onQ Library session',None,None,None,0)
                    (self.store.state/'profiles'/('chrome-'+service+'.session')).write_bytes(encrypted)
                await ctx.close()
            except Exception: pass
        if self.pw: await self.pw.stop()

async def check_onq(page):
    if 'onq.queensu.ca' not in page.url or '/d2l/' not in page.url:
        raise SignInNeeded('Sign in to onQ in the dedicated browser, then retry.')
    if await page.locator('input[type=password]').count():
        raise SignInNeeded('onQ needs sign-in.')
