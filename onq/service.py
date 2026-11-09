import asyncio
import json
from datetime import datetime,timezone
from .store import now
from .browser import Browsers,SignInNeeded,ActionNeeded
from .collector import Collector
from .publisher import Publisher, project_url
from .scheduling import next_run
from .bundles import build
from .handoff import Handoff
from .harness_jobs import HarnessJobs
from .publishing_pilot import run_pilot

class Service:
    def __init__(self,store):
        self.store=store; self.browsers=Browsers(store); self.collector=Collector(store,self.browsers)
        self.publisher=Publisher(store,self.browsers); self.lock=asyncio.Lock(); self.task=None; self.scheduler=None; self.active=None

    def publishing_verified(self, course):
        if not course.get('project'):
            return False
        project = project_url(course['project'])
        approvals = self.store.setting('publishing_verified_projects') or {}
        if isinstance(approvals, dict) and approvals.get(course['id']) == project:
            return True
        return bool(self.store.rows(
            "SELECT 1 FROM harness_jobs j JOIN settings s ON s.key='source_migration_' || j.id "
            "WHERE j.course=? AND j.project=? AND j.status='verified' "
            "AND json_extract(s.value,'$.phase')='verified' "
            "AND json_extract(s.value,'$.project')=j.project "
            "AND json_extract(s.value,'$.release')=j.release LIMIT 1",
            (course['id'], project),
        ))

    def automatic_publishing(self, course):
        return (self.publishing_verified(course)
                and course.get('auto_publish_project') == project_url(course['project']))

    async def publish_job(self, course, harness, job):
        if not self.publishing_verified(course):
            raise ActionNeeded('Publishing is disabled until the project passes the app pilot.')
        if not job:
            raise ActionNeeded('Collect or import materials before publishing.')
        self.active = {'course': course['name'], 'stage': 'Checking project storage'}
        limits = await self.publisher.source_limits(min(self.store.setting('max_pdf_mb'), 40) * 1024**2)
        self.active = {'course': course['name'], 'stage': 'Replacing and verifying Sources'}
        count = await harness.publish_release(job['id'], course, self.publisher, limits)
        self.store.update_course(course['id'], cloud_status='Verified')
        return count

    def start(self,cids=None,mode='sync',trigger='manual'):
        if self.task and not self.task.done(): raise ActionNeeded('A run is already in progress. Please wait for it to finish.')
        if self.lock.locked(): raise ActionNeeded('The browser is busy; try again shortly.')
        self.task=asyncio.create_task(self.run(cids,mode,trigger))

    async def run(self,cids,mode,trigger='manual'):
        async with self.lock:
            courses=[c for c in self.store.courses() if (c['id'] in cids if cids is not None else c['enabled'])]
            if mode=='discover':
                rid=self.store.start_run(None,'discover'); self.active={'stage':'Discovering courses'}
                try:
                    count=await self.collector.discover(); self.store.finish_run(rid,'success',f'Checked {count} enrollments.')
                except Exception as e: self.store.finish_run(rid,'action-needed',str(e)[:500])
                finally: self.active=None
                return
            for c in courses:
                rid=self.store.start_run(c['id'],mode); self.active={'course':c['name'],'stage':mode}
                changed=0; problems=[]; local_ok=False; interrupted=False
                try:
                    if mode=='verify':
                        await self.publisher.verify(c)
                        self.store.finish_run(rid,'success','Cloud upload and replacement verified; test files removed.')
                        continue
                    if mode=='pilot':
                        self.active={'course':c['name'],'stage':'Running synthetic publishing pilot'}
                        count = await run_pilot(self.store, c, self.publisher)
                        self.store.finish_run(rid,'success',f'Pilot replacement and rollback verified; {count} Sources.')
                        continue
                    if mode=='publish':
                        if not self.publishing_verified(c):
                            raise ActionNeeded('Publishing is disabled until the project passes the app pilot.')
                        harness = HarnessJobs(self.store)
                        job = await asyncio.to_thread(harness.enqueue, c, trigger)
                        count = await self.publish_job(c, harness, job)
                        self.store.finish_run(rid,'success',f'Verified release in project with {count} visible Sources.')
                        continue
                    if mode=='sync':
                        self.store.update_course(c['id'],local_status='Collecting')
                        changed,problems=await self.collector.collect(c)
                    if mode in ('sync','build'):
                        self.active={'course':c['name'],'stage':'Building bundles'}
                        release,_=await asyncio.to_thread(build,self.store,c)
                        local_ok=True
                        self.store.update_course(c['id'],last_check=now(),new_count=changed,
                            local_status='Updated with coverage notes' if problems else 'Up to date',cloud_status='Pending upload')
                    else: release=self.store.latest(c['id'])
                    if not release: raise ActionNeeded('Collect or import materials before publishing.')
                    if mode=='sync':
                        harness = HarnessJobs(self.store)
                        job = await asyncio.to_thread(harness.enqueue, c, trigger)
                        if job and self.automatic_publishing(c):
                            count = await self.publish_job(c, harness, job) if job['status'] != 'verified' else None
                            if count is None:
                                self.store.update_course(c['id'], cloud_status='Verified')
                            message = ('Current release was already verified.' if count is None else
                                       f'Published and verified {count} visible Sources.')
                            self.store.finish_run(rid,'partial' if problems else 'success',message,changed)
                            continue
                    ready=Handoff(self.store).summary(c)
                    label=f'{ready["pending"]} ready for manual upload' if ready['pending'] else 'Uploaded — confirmed by you'
                    if ready['removal_pending']:label+=f'; {ready["removal_pending"]} obsolete files to review'
                    self.store.update_course(c['id'],cloud_status=label)
                    self.store.finish_run(rid,'partial' if problems else 'success',f'{changed} new or revised originals.'+(' Coverage notes: '+', '.join(problems) if problems else ''),changed)
                except asyncio.CancelledError:
                    interrupted=True
                    self.store.finish_run(rid,'interrupted','Worker stopped; the interrupted sync is due again on startup.',changed)
                    if mode=='sync': self.store.update_course(c['id'],next_run=now())
                    raise
                except (SignInNeeded,ActionNeeded) as e:
                    status='Sign-in needed' if isinstance(e,SignInNeeded) else 'Action needed'
                    field='cloud_status' if local_ok or mode in ('publish','verify','pilot') else 'local_status'
                    self.store.update_course(c['id'],**{field:status})
                    self.store.finish_run(rid,'action-needed',str(e),changed)
                except Exception as e:
                    field='cloud_status' if local_ok or mode in ('publish','verify','pilot') else 'local_status'
                    self.store.update_course(c['id'],**{field:'Error'})
                    self.store.finish_run(rid,'error',f'{type(e).__name__}: {str(e)[:500]}',changed)
                finally:
                    current=self.store.course(c['id'])
                    schedule=current.get('schedule') or self.store.setting('schedule')
                    if mode=='sync' and not interrupted: self.store.update_course(c['id'],next_run=next_run(schedule))
                    self.active=None

    async def loop(self):
        for c in self.store.courses():
            if not c.get('next_run') or not self.store.setting('startup_catchup'):
                self.store.update_course(c['id'],next_run=next_run(c.get('schedule') or self.store.setting('schedule')))
        while True:
            try:
                if not self.store.setting('paused') and not self.lock.locked() and not (self.task and not self.task.done()):
                    current=datetime.now(timezone.utc)
                    due=[c['id'] for c in self.store.courses() if c['enabled'] and c.get('next_run') and datetime.fromisoformat(c['next_run'])<=current]
                    if due: self.start(due,trigger='schedule')
            except Exception as e:
                rid=self.store.start_run(None,'scheduler'); self.store.finish_run(rid,'error',str(e)[:500])
            await asyncio.sleep(20)

    async def close(self):
        if self.scheduler: self.scheduler.cancel()
        if self.task and not self.task.done():
            self.task.cancel()
            try: await self.task
            except asyncio.CancelledError: pass
        await self.browsers.close()
