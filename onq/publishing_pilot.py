"""One-course live pilot using a separate archive and operation journal."""
import asyncio
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace
from uuid import uuid4

from .browser import ActionNeeded
from .bundles import build
from .harness_jobs import HarnessJobs
from .publisher import UploadNotSubmitted, project_url
from .store import SEEDS, Store, now

PILOT_PROJECT = next(url for _, name, url in SEEDS if name == 'CISC 204')
PILOT_PROJECT = f'https://chatgpt.com/g/{PILOT_PROJECT}/project'
ORIGINALS = {'assignments.pdf', 'cisc204master.md', 'lecturesandinfo.pdf'}


def check_pilot_course(course):
    if not course.get('project') or project_url(course['project']) != PILOT_PROJECT:
        raise ActionNeeded('The scoped pilot is limited to the existing CISC 204 project.')


def pilot_upload_status(store):
    path = store.state / 'publishing-pilot' / 'state' / 'library.sqlite3'
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.2)) as db:
            rows = db.execute(
                "SELECT name,status FROM source_uploads WHERE project=? "
                "AND course=(SELECT json_extract(value,'$') FROM settings WHERE key='pilot_course') "
                "AND status IN ('pending','reconciled','absent-reviewed','restoring')",
                (PILOT_PROJECT,)
            ).fetchall()
    except sqlite3.Error:
        return None
    if len(rows) != 1:
        return None
    name, status = rows[0]
    return {'name': name, 'status': status} if name.startswith('onqa-pilot') else None


async def reconcile_pilot_restore(pilot, browser, cid, name):
    rows = pilot.rows(
        "SELECT u.hash,u.size,u.backup,r.baseline FROM source_uploads u JOIN source_removals r "
        "ON u.project=r.project AND u.name=r.name "
        "WHERE u.project=? AND u.course=? AND u.name=? AND u.status='restoring'",
        (PILOT_PROJECT, cid, name)
    )
    expected = ORIGINALS | {name}
    if len(rows) != 1 or set(json.loads(rows[0]['baseline'])) != expected:
        raise ActionNeeded('The synthetic restore does not match the recorded baseline.')
    prior = rows[0]
    HarnessJobs(pilot).verified_backup(prior, name)
    if set(await browser.inspect_sources(PILOT_PROJECT)) != expected:
        raise ActionNeeded('The restored pilot inventory has not been confirmed.')
    await browser.verify_source(PILOT_PROJECT, name, prior['hash'], prior['size'])
    with pilot.connect() as db:
        changed = db.execute(
            "UPDATE source_uploads SET status='reconciled',updated=? "
            "WHERE project=? AND course=? AND name=? AND status='restoring'",
            (now(), PILOT_PROJECT, cid, name)
        ).rowcount
        if not changed:
            raise ActionNeeded('The pilot restore record changed during verification.')
        db.execute("INSERT OR REPLACE INTO settings VALUES ('pilot_restore_readback_verified','true')")
    return 'reconciled'


async def review_pilot_upload(store, course, browser, name):
    """Reconcile the first synthetic upload without claiming deletion ownership."""
    check_pilot_course(course)
    folder = store.state / 'publishing-pilot'
    if not (folder / 'state' / 'library.sqlite3').is_file():
        raise ActionNeeded('No pilot journal exists to review.')
    pilot = Store(folder / 'state', folder / 'library')
    cid = pilot.setting('pilot_course')
    if not cid or not name.startswith('onqa-pilot'):
        raise ActionNeeded('Only the marked synthetic Source can be reviewed here.')
    first_name = pilot.setting('pilot_first_name')
    if first_name:
        if first_name != name:
            raise ActionNeeded('The selected Source does not match the synthetic restore.')
        if pilot.setting('pilot_restore_readback_verified'):
            if set(await browser.inspect_sources(PILOT_PROJECT)) != ORIGINALS:
                raise ActionNeeded('Remove only the reconciled synthetic Source before restarting the pilot.')
            with pilot.connect() as db:
                db.execute(
                    "DELETE FROM settings WHERE key IN ('pilot_course','pilot_first_name',"
                    "'pilot_restore_readback_verified','pilot_rollback_verified','pilot_completed')"
                )
            return 'restart-ready'
        return await reconcile_pilot_restore(pilot, browser, cid, name)
    pending = pilot.rows(
        "SELECT job,name,hash,size,status FROM source_uploads WHERE project=? AND course=? AND status IN ('pending','reconciled')",
        (PILOT_PROJECT, cid)
    )
    if len(pending) != 1 or pending[0]['name'] != name:
        raise ActionNeeded('The selected Source does not match the pending synthetic upload.')
    harness = HarnessJobs(pilot)
    job = harness.validate(pending[0]['job'], pilot.course(cid))
    if job['project'] != PILOT_PROJECT or len(job['files']) != 1:
        raise ActionNeeded('The staged pilot does not match the pending upload.')
    file = job['files'][0]
    if (file['upload_name'], file['hash'], file['size']) != (name, pending[0]['hash'], pending[0]['size']):
        raise ActionNeeded('The staged pilot bytes do not match the pending upload.')
    inventory = set(await browser.inspect_sources(PILOT_PROJECT))
    if inventory == ORIGINALS | {name}:
        await browser.verify_source(PILOT_PROJECT, name, file['hash'], file['size'])
        status = 'reconciled'
    elif inventory == ORIGINALS:
        status = 'absent-reviewed'
    else:
        raise ActionNeeded('The exact original Sources inventory was not confirmed; retry remains blocked.')
    with pilot.connect() as db:
        changed = db.execute(
            "UPDATE source_uploads SET status=?,updated=? "
            "WHERE project=? AND name=? AND job=? AND status=?",
            (status, now(), PILOT_PROJECT, name, job['id'], pending[0]['status'])
        ).rowcount
    if not changed:
        raise ActionNeeded('The pending pilot record changed during review.')
    return status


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
