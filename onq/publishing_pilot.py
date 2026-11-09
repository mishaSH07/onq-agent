"""One-course live pilot using a separate archive and operation journal."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4

from .browser import ActionNeeded
from .bundles import build
from .harness_jobs import HarnessJobs
from .publisher import UploadNotSubmitted, project_url
from .store import SEEDS, Store

PILOT_PROJECT = next(url for _, name, url in SEEDS if name == 'CISC 204')
PILOT_PROJECT = f'https://chatgpt.com/g/{PILOT_PROJECT}/project'
ORIGINALS = {'assignments.pdf', 'cisc204master.md', 'lecturesandinfo.pdf'}


def check_pilot_course(course):
    if not course.get('project') or project_url(course['project']) != PILOT_PROJECT:
        raise ActionNeeded('The scoped pilot is limited to the existing CISC 204 project.')


async def run_pilot(store, course, browser):
    check_pilot_course(course)
    folder = store.state / 'publishing-pilot'
    pilot_store = Store(folder / 'state', folder / 'library')
    course_id = pilot_store.setting('pilot_course')
    if course_id is None:
        course_id = 'pilot' + uuid4().hex
        pilot_store.save_course({**course, 'id': course_id, 'name': 'CISC 204 synthetic pilot'})
        pilot_store.set_setting('pilot_course', course_id)
    synthetic = pilot_store.course(course_id)
    harness = HarnessJobs(pilot_store)

    def stage(generation):
        payload = f'# Synthetic onQ publishing pilot, generation {generation}\n\nNo course content.\n'.encode()
        pilot_store.ingest(synthetic, 'pilot', 'Synthetic pilot', 'https://example.invalid/pilot',
                           payload, 'pilot.md', 'course-info')
        build(pilot_store, synthetic)
        return harness.enqueue(synthetic)

    async def require_inventory(expected):
        if set(await browser.inspect_sources(PILOT_PROJECT)) != expected:
            raise ActionNeeded('Pilot Sources differ from the expected inventory. Preserve the three course files and review the marked fixtures.')

    limits = await browser.source_limits(1024**2)
    first_name = pilot_store.setting('pilot_first_name')
    if first_name is None:
        first = await asyncio.to_thread(stage, 1)
        first_name = first['files'][0]['upload_name']
        names = set(await browser.inspect_sources(PILOT_PROJECT))
        if names not in (ORIGINALS, ORIGINALS | {first_name}):
            raise ActionNeeded('Free the fourth slot by removing only the previous synthetic pilot file.')
        await harness.publish_release(first['id'], synthetic, browser, limits)
        await require_inventory(ORIGINALS | {first_name})
        pilot_store.set_setting('pilot_first_name', first_name)

    second = await asyncio.to_thread(stage, 2)
    second_file, = second['files']
    second_name = second_file['upload_name']
    if not pilot_store.setting('pilot_rollback_verified'):
        await require_inventory(ORIGINALS | {first_name})

        class SimulatedRejection(UploadNotSubmitted):
            pass

        async def reject_replacement(project, path, digest, size, capacity):
            if path.name == second_name:
                raise SimulatedRejection('Pilot stopped before handing replacement bytes to Chrome.')
            return await browser.upload_source(project, path, digest, size, capacity)

        fixture_browser = SimpleNamespace(
            inspect_sources=browser.inspect_sources, verify_source=browser.verify_source,
            remove_source=browser.remove_source, upload_source=reject_replacement
        )
        try:
            await harness.publish_release(second['id'], synthetic, fixture_browser, limits)
        except SimulatedRejection:
            await require_inventory(ORIGINALS | {first_name})
        else:
            raise ActionNeeded('The controlled pilot rollback was not exercised.')
        pilot_store.set_setting('pilot_rollback_verified', True)

    if pilot_store.setting('pilot_completed'):
        await require_inventory(ORIGINALS | {second_name})
        await browser.verify_source(PILOT_PROJECT, second_name, second_file['hash'], second_file['size'])
        return len(ORIGINALS) + 1

    current = set(await browser.inspect_sources(PILOT_PROJECT))
    if current not in (ORIGINALS | {first_name}, ORIGINALS | {second_name}):
        raise ActionNeeded('The replacement pilot inventory changed; review Sources before proceeding.')
    count = await harness.publish_release(second['id'], synthetic, browser, limits)
    await require_inventory(ORIGINALS | {second_name})
    pilot_store.set_setting('pilot_completed', True)
    return count
