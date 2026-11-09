"""Read-only preflight for migrating existing user-managed Sources."""
import json
import re
from hashlib import file_digest

from .browser import ActionNeeded
from .harness_jobs import HarnessJobs


async def review_migration(store, course, job_id, backup_id, browser):
    if not re.fullmatch(r'[a-f0-9]{32}', backup_id):
        raise ValueError('Select a valid Source backup identifier.')
    job = HarnessJobs(store).validate(job_id, course)
    if job.get('format') != 'compact-v1':
        raise ActionNeeded('Stage a compact publishing snapshot before migration review.')
    project = job['project']
    root = store.root.resolve()
    folder = (root / 'Cloud Source Backups' / course['id'] / backup_id).resolve()
    if not folder.is_relative_to(root):
        raise ActionNeeded('The Source backup is outside the archive.')
    try:
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        entries = manifest['files']
        existing = sorted(entry['name'] for entry in entries)
        if manifest['project'] != project or not existing or len(existing) != len(set(existing)):
            raise ActionNeeded('The backup manifest does not match the exact project inventory.')
        for entry in entries:
            path = (folder / entry['file']).resolve()
            if path.parent != folder or path.stat().st_size != entry['size']:
                raise ActionNeeded('The saved Source backup bytes do not match the manifest.')
            with path.open('rb') as stream:
                if file_digest(stream, 'sha256').hexdigest() != entry['sha256']:
                    raise ActionNeeded('The saved Source backup bytes do not match the manifest.')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ActionNeeded('The saved Source backup could not be verified.') from exc

    page = await browser.open_sources(project)
    if sorted(await browser.source_names(page, project)) != existing:
        raise ActionNeeded('The live Sources differ from the backup. Take a new backup before planning.')
    for entry in entries:
        await browser.verify_source_on_page(page, project, entry['name'], entry['sha256'], entry['size'])
    await browser.confirm_source_inventory(project, existing)
    limits = await browser.source_limits(min(store.setting('max_pdf_mb'), 40) * 1024**2)
    replacements = job['files']
    if any(file['upload_name'] in existing for file in replacements):
        raise ActionNeeded('A staged upload name already exists in the project. Review ownership first.')
    if (len(replacements) > limits['max_files']
            or any(file['size'] > limits['max_file_bytes'] for file in replacements)):
        raise ActionNeeded('The staged replacement does not fit the current project limits.')
    incoming_bytes = sum(file['size'] for file in replacements)
    backup_bytes = sum(entry['size'] for entry in entries)
    if incoming_bytes + backup_bytes > limits['available_bytes']:
        raise ActionNeeded('Available account storage cannot cover replacement and backup restoration.')
    return {
        'project': project, 'release': job['release'], 'backup': backup_id,
        'existing': existing, 'replacement': replacements,
        'minimum_removals': max(0, len(existing) + len(replacements) - limits['max_files']),
        'incoming_bytes': incoming_bytes, 'backup_bytes': backup_bytes,
    }
