# OnQ Agent continuation handoff

Updated December 8, 2026, America/Toronto.

## Authentication recovery update

Version 0.4.17 keeps the existing local Windows scheduler and dedicated onQ/ChatGPT profiles. Both manual sign-in actions now open normal dedicated Chrome; complete authentication yourself and use its menu to Exit before retrying. The worker detects visible CAPTCHA/MFA, redirects, expired responses and authentication HTML, checkpoints DPAPI-encrypted session cookies after successful authentication checks, and filters expired snapshot cookies. Shutdown always closes the browser even if saving fails.

A scheduled authentication blocker opens Activity and requests a Windows notification. A collection sign-in blocker prevents repeated collection attempts in that batch; a shared publishing blocker pauses further publishing while other selected courses can still collect and stage. The next scheduled/manual run can resume normally. Original deduplication, fresh bundle naming, staged-job recovery and publication safeguards remain intact.

Read-only live checks authenticated onQ in two independent processes with the existing profile. ChatGPT still requested human verification; that check stopped without challenge interaction or remote file changes. Use Ready for ChatGPT / Open dedicated Chrome, complete verification yourself, Exit, then Resume publishing. Do not recollect merely to retry publishing. Server expiry/revocation, future CAPTCHA and MFA cannot be prevented by profile persistence; an actual Windows reboot was not performed.

The historical publishing/ownership checkpoint below is not a current inventory claim; recheck it before recovery operations.

## Start here

Read `AGENTS.md`, `README.md`, this file, and the latest checkpoint at the top of `PROGRESS.md` before changing code or operating the live worker. Treat observations below as a checkpoint, not a guarantee of current runtime state: scheduled or manual runs may have happened since.

The working repository is `mishaSH07/onq-agent`, on `master`. The code baseline for this handoff is `d3d6f65` (the handoff itself is a later documentation commit). The repository is public and is the ongoing source of truth. The separate `onq-agent-public` repository is an older sanitized copy and is outside this task.

Before continuing, check Git status, fetch the remote, compare `HEAD` with `origin/master`, and read the live health/state endpoints. Do not replace existing user edits or assume an empty desktop-project folder is the app checkout. The local project handoff identifies the actual Windows checkout.

## Installed version and deployment

- Current source and running app version: **0.4.17**, desktop protocol 2.
- Installed portable app: `release/auth-session-recovery/win-unpacked/OnQ Agent.exe` inside the actual checkout. The worker runs from that package's `resources/worker/onq-worker.exe`.
- Both the existing desktop shortcut and Windows startup shortcut point to this package. The startup shortcut retains `--background`.
- Health/dashboard: `http://127.0.0.1:8765`. At this checkpoint the worker was idle.
- Source, installed package, and live state are separate. Editing source or pushing GitHub does not update the installed worker.
- The previous tested 0.4.16 package remains at `release/wait-for-transfer/win-unpacked` for rollback; the older 0.4.15 package also remains at `release/retry-partial-upload/win-unpacked` for rollback. Obsolete older packages and temporary build/cache folders were moved to a separate local build archive during the December 1 cleanup; they were not permanently deleted. Only the current and rollback packages remain under `release/`. Before upgrading, wait for idle and use the normal local shutdown action. Preserve the worker lock, course archive, profile, approvals, settings, and upload/removal journals.

## Latest live publishing state

All four courses successfully published their newly named releases on November 30, with exact Sources inventory and downloaded-byte verification. **A later sync changed the current state:**

| Course | Current release at this checkpoint | Staged files | Automatic publishing |
| --- | --- | ---: | --- |
| CISC 204 | Pending; action needed | 4 | Enabled |
| CISC 220 | Verified current | 3 | Enabled |
| CISC 235 | Verified current | 4 | Enabled |
| ECON 212 | Verified current | 3 | Enabled |

CISC 204's later sync started November 30 around 9:59 p.m. Toronto time and found zero changed originals. It built/staged a fresh release, as requested, but publishing stopped with: **"The owned Source was not found; reconcile before removal."** Its last verified release remains the earlier successful one, verified around 8:51 p.m. No pending-upload or pending-removal review action was exposed at this checkpoint. Do not describe all four courses as currently verified without a new check.

The other three courses were verified by later runs around 10:08 p.m., 10:16 p.m., and 11:10 p.m. respectively. There were 1,857 preserved versions and 1,695 indexed source files. Collection coverage notes remain distinct from publishing verification.

### First app task if the user asks to continue recovery

1. Recheck live worker state and the latest course activity. Respect any active run or browser lock.
2. For CISC 204, read the exact saved project destination, current staged job, live Sources inventory, ownership records, and rollback backups through the existing guarded flow. Obtain private identifiers from local state, not this public file.
3. Identify which owned Source is missing and whether the inventory is still loading, a prior operation changed it, or a real discrepancy exists. This blocker has **not** yet been diagnosed; do not assume a new code defect or clear ownership records.
4. Use the current staged real bundle; do not collect again merely to retry publication. Preserve existing project approvals and automatic settings. Skip courses still current.
5. If a code defect is confirmed, reproduce it with isolated fixtures before editing. Keep exact destination, inventory, storage, ownership, download-byte checks, journals, and rollback safeguards. If live recovery stays blocked, explain the specific discrepancy and use **Ready for ChatGPT → Manual upload** for the staged bundle. Manual confirmation is not automatic verification.

## User requirements and completed fixes

- Every successful sync creates a fresh release and refreshes **all** bundle filenames, even if source materials are unchanged. Example: `CISC235-11-30-2026-8.21PM-master.md`. All files within one release use its Toronto timestamp; numbered suffixes handle collisions. Retrying/repairing the same staged release preserves its names and journal bindings.
- Original source revisions and prior bundles remain preserved. The filename date describes a bundle refresh, not proof that the original content changed.
- Version 0.4.13 implemented whole-bundle naming, forced sync refresh, and explicit interrupted-removal review. Version 0.4.14 bound recovery to a reviewed exact inventory and permitted restored sibling originals only with existing app ownership, intact backups, and verified downloaded bytes.
- Version 0.4.16 includes partial-bundle pending-upload retry. Previously uploaded siblings must match the same staged job and verified bytes. A late-arriving pending file is verified instead of uploaded again; remaining files then continue normally. Unrelated files, missing verified siblings, and conflicting records block recovery.
- A live upload defect was reproduced: ChatGPT displayed an optimistic file row while its transfer was only 60% complete. The app tried Download too early and then navigated, interrupting the transfer. The publisher now waits in the same Source row for visible upload progress to finish, bounded to five minutes, before readback/navigation. Timeout leaves the outcome uncertain; it does not grant ownership or clear the journal.
- Version 0.4.12 also fixed disconnected dedicated browser-context reuse, retained Storage-tab ownership, and preflight removal failures incorrectly leaving an uncertain removal record.

## Browser and data safeguards

Preserve the dedicated Chrome profile. Do not close ordinary Chrome, clear browser data, bypass Cloudflare, or repeatedly refresh verification pages. Sign-in, MFA, and human verification are completed by the user in the identified dedicated window. Follow the current Computer Use tool's documented takeover flow when manual interaction is required.

For normal dedicated sign-in opened by the app, the user completes sign-in and exits that dedicated Chrome window through its menu to release the profile. Once the worker opens Chrome for publishing, leave its window/tab running through completion. These are different stages.

Use the existing app/API operations rather than editing live SQLite records. Local mutations require the dashboard request header `X-OnQ-Client: dashboard`; the worker remains loopback-only. Preserve global locks, exact project checks, storage checks, ownership, upload/removal journals, and rollback backups.

Live configuration/state is under `%LOCALAPPDATA%/onQ Library`; the archive root is configured in the dashboard. Read-only project mirrors, their `sources/` folders, and Originals are inputs, not places to reseed or overwrite. Keep credentials, browser profiles, cookies, encrypted session snapshots, logs, live databases, course materials, project/document identifiers, and live screenshots out of Git and handoff files.

## Relevant implementation and validation

- `onq/browser.py`: dedicated profile/session/context lifetime and manual sign-in recovery.
- `onq/publisher.py`: exact Storage/Sources navigation, inventory, upload progress, downloads, and byte verification.
- `onq/harness_jobs.py`: durable staging, ownership, recovery reviews, uploads/removals, and rollback.
- `onq/service.py`: sync/build/publish modes, shared lock, automatic publishing, and Resume publishing.
- `onq/bundles.py`: release construction and forced refresh after successful sync.
- `onq/app.py`, `web/src/main.tsx`: guarded API and dashboard confirmation flows.

Latest completed validation for 0.4.16: **122 Python tests passed**, **four Electron tests passed**, frontend build, frozen worker, and Windows packaging succeeded. Live verification subsequently completed all four newly named bundles; the later CISC 204 discrepancy above is newer than that successful checkpoint.

```powershell
.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix desktop test
.\build-desktop.ps1 -OutputDirectory '../release/<new-build-folder>'
```

Use isolated temporary state/libraries for fixtures. No fixture uploads to live projects. Run checks appropriate to subsequent changes; documentation-only handoffs do not require rebuilding the app. Record verified checkpoints in `PROGRESS.md`, keep public notes free of private paths/identifiers, scan staged changes for secrets, and push scoped source changes to the working repository.
