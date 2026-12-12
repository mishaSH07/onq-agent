# OnQ Agent continuation handoff

Updated December 12, 2026, America/Toronto.

## Supervised collection and ChatGPT publishing verified

The user completed authentication in the worker-owned onQ browser and left it open. A single collection batch then completed both active courses: CISC 220 preserved 12 new/revised original versions and CISC 235 preserved nine. All 1,936 earlier original versions remain intact, with no duplicate per-item/hash records. Both courses generated fresh releases and automatically replaced their permanent Current Bundles views, including newly timestamped PDFs whose bytes were unchanged. CISC 220 has three upload files and CISC 235 has four; every current filename, size and SHA-256 matches its authoritative compact staged snapshot. All raw release file hashes and PDF mapping bounds passed; all 2,366 raw PDF pages were retained in compact upload files. No download-error source records or conversion failures were recorded. External/unavailable resources and explicit bundle coverage exclusions remain coverage limits, not silently included materials.

The worker is idle on installed 0.4.18. CISC 204 and ECON 212 remain disabled; their records, releases, jobs, ownership and current-file hashes match the earlier baseline. Original Desktop course folders are unchanged. All four Quick Access paths still point to the permanent folders after replacement; both active pins were opened in Explorer and displayed the newly timestamped files. No application code changed or tests were repeated for this operational verification. Private source, integrity and run evidence remains outside Git.

On December 12, resumed publishing successfully verified both exact current releases: **three CISC 220 Sources and four CISC 235 Sources**. Publishing checked the exact saved projects, ownership/rollback backups, final inventories and downloaded file bytes before marking each release verified. A separate final readback again matched each complete staged filename inventory. Current ownership rows match the exact job, project, hashes and sizes, and their local backup bytes pass SHA-256. Both courses have no pending current release, automatic publishing remains enabled, and the worker is idle. This resume created only two successful publishing runs: no collection, generation, new original versions or filename changes occurred. All 14 permanent files remain byte-identical to the verified refreshed releases; completed-course data and original Desktop folders are unchanged. Private final evidence is stored outside Git.

The initial automated ChatGPT window remained stuck at human verification. Opened the app's normal dedicated Chrome flow with the same saved profile; the user completed sign-in/verification personally. Normal Chrome menu Exit released that dedicated profile without closing ordinary Chrome, then Resume publishing completed both courses. Prefer this documented normal dedicated sign-in handoff over leaving a stuck worker-controlled verification page open indefinitely. Once the worker opens Chrome for publishing, leave its window running through completion. No challenge bypass, browser security changes or ownership/journal resets were used. Earlier onQ normal-browser handoff attempts were blocked by a retained dedicated process and then identity-provider sign-in; the exact session-handoff failure cause remains unestablished. Reusing the user-authenticated worker-owned onQ session completed collection. No Windows reboot or guarantee of future service-side authentication retention is claimed.

## Permanent upload folders — current checkpoint

Version **0.4.18** is installed at `release/current-bundles-verified/win-unpacked`; the live worker and both existing shortcuts use that reviewed package, and startup retains `--background`. The installed worker executable hash matches the reviewed build. A final fault-injection review reproduced an interruption immediately after journal creation, before preparation; a durable ready marker now distinguishes that untouched-old-directory state from an installed new directory. This fix is included in the installed package. The previous 0.4.17 package at `release/auth-session-recovery/win-unpacked` remains intact for rollback. Older checkpoints below are historical.

CISC 204 and ECON 212 have collection disabled; CISC 220 and CISC 235 remain enabled. Publishing approvals, destinations and automatic publishing settings are preserved. Disabled courses retain their originals, releases, staged jobs, ownership and history.

`onq/current_bundles.py` maintains `<configured archive>/Current Bundles/<readable course folder>`. The four requested folders are `cisc204`, `cisc220`, `cisc235`, and `econ212`. Their authoritative files are the exact compact Harness Queue snapshot (`upload_name`, size and SHA-256), not the raw Project Bundles manifest or the older manual Upload Queue format. Current folders contain no application metadata. Sync/build refreshes the local view before any browser publishing; startup reconciles existing releases, including disabled courses, without collecting. Courses without a project can prepare local compact files too. No reminder feature or publishing workflow change was introduced.

Course-to-folder mappings persist in settings. Complete verified copies are prepared under `_current-bundles`, outside the visible folders, before a journaled two-directory rename. Copies isolate user edits from immutable archives and avoid links/OneDrive link assumptions. Old owned files disappear from the current view; unrelated files are copied through and additional recovery copies are retained outside it. Edited managed files, conflicting unrelated filenames and directory links/junctions block replacement. Failed collection/generation does not refresh the view. Startup recovers an interrupted replacement by restoring the old directory or committing a fully verified new one. Windows can briefly report the path unavailable between renames; this is not a continuously available atomic directory exchange.

Installed verification populated all four views from existing snapshots: 4, 3, 4 and 3 files respectively, with exact filename/SHA-256 matches. Restarting into the reviewed package retained all 14 exact files. Completed-course records, release/job/ownership history and original Desktop course folder inventories were preserved; the complete release, staged-job, ownership, original-version and source-item tables match the private baseline backup. Each replacement Quick Access pin was opened in Explorer and checked against its upload files. Lowercase names and relative course ordering are preserved; Windows appended the course group after an existing unrelated pin rather than retaining its exact previous position. Unrelated pinned targets/order are unchanged. A drag intended to restore position created a shortcut; that task-created shortcut was identified and removed, and exact folder inventories were rechecked. Private pin, shortcut, database and integrity evidence stays outside Git.

The initial supervised attempt stopped for onQ sign-in before collection. The later successful live-session batch and subsequent verified ChatGPT publishing are described in the latest checkpoint above. Do not recollect completed courses or recollect merely to retry publication.

Validation: final Python suite **160 passed, one skipped** (directory symlink creation requires Windows privileges), with the existing Starlette/httpx deprecation warning. Four Electron tests passed. TypeScript/Vite, PyInstaller and Windows packaging passed. Isolated regressions cover initial creation, subsequent/unchanged syncs, obsolete-file removal, user-file conflicts, failed collection/generation/copy, interrupted journal creation, old/new swaps and initial installation, restart reconciliation, disabled-course preservation, all course mappings, and publishing failure independence. Actual Windows reboot, hardware power loss and remote OneDrive convergence were not exercised.

Recovery: preserve `_current-bundles` receipts, pending journals, prepared/previous directories and preserved user files. Restart 0.4.18 for normal recovery; do not clear these records to resolve a conflict. For rollback, wait for idle, shut down the worker normally, close the tray app, point both existing shortcuts back to the retained 0.4.17 package (keep startup `--background`) and reopen it. Archive/database/profile rollback is unnecessary for this additive change. Old packages leave Current Bundles as the last valid static copies; automatic local refresh requires 0.4.18 or later. Private baseline database and original pin/shortcut evidence remain available locally for a separately reviewed recovery; do not blindly replace a newer database with that baseline.

Future enhancement, **not implemented**: retain scheduled collection and local bundle preparation, then replace automatic browser publishing with a Windows ready notification and explicit manual-upload acknowledgment. Keep that future reminder layer downstream of successful local refresh. Existing browser publishing remains enabled and unchanged; there are no new reminder settings or notifications.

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
