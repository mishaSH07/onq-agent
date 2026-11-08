# onQ Library

A private Windows desktop application for course-material collection. Runs on one laptop or desktop at a time. Its local backend is internal to the desktop window.

## Open and use

Double-click **onQ Library** on the desktop, or open `release\win-unpacked\onQ Library.exe`. Keep the entire `win-unpacked` folder together when copying the portable app. Python and Node.js are bundled or unnecessary for running the packaged app. The worker also starts at Windows sign-in.

1. Connect onQ and complete sign-in/2FA in its dedicated Chrome window.
2. Discover courses. Enable the courses you want; old enrollments are disabled by default.
3. Connect ChatGPT in its separate normal Chrome window. Complete sign-in yourself, then close that dedicated window so the app can verify the same profile. In a course's settings, confirm its project URL and run **Verify cloud sync**. Google authentication rejection is a blocker, not a successful login; security checks are never disabled.
4. **Sync now** collects files, builds bundles, and attempts publishing. **Files → Rebuild bundles** and **Retry cloud upload** operate independently.
5. Use **Automations** for daily, weekly, interval, or manual schedules. Per-course schedules override the default. **Pause schedules** does not prevent manual runs.

The default is daily at 7 p.m. America/Toronto. After sleep or shutdown, one missed run catches up when the worker is available. It does not wake the computer or run while powered off. A single-worker lock prevents two instances on this computer.

## Storage and behavior

The default library is the Windows Documents folder under `onQ Library` (Documents may be redirected to OneDrive). The existing Desktop `queens` folder is never edited automatically.

- **Originals:** immutable content-addressed revisions, grouped by semester/course. The database records retrieval dates and source URLs.
- **Project Bundles:** current PDF volumes, full-text/code Markdown, source inventory, and exact original-to-bundle page mappings.
- **Bundle History:** legacy earlier releases. New releases use immutable subfolders under Project Bundles and are listed in the dashboard's release history. Failed builds leave the last successful release in place.
- **Converted:** derived Office PDFs, cached by original content hash. These are not source originals.

Metadata, run history, managed-upload ownership, and dedicated browser profiles live in `%LOCALAPPDATA%\onQ Library`. Session-cookie snapshots are encrypted using the Windows user's DPAPI key. No passwords or 2FA codes are stored by the application. Session expiry still requires you to reconnect; the app cannot bypass 2FA.

PDFs are merged without rewriting their page contents. Word and PowerPoint originals are retained and converted using installed Microsoft Office with macros disabled and read-only opening. Notebooks/code are never executed. Archive members are read into generated paths without extracting arbitrary ZIP filenames to disk. Media originals remain separate; streaming services are listed as external coverage gaps.

The collector uses the authenticated browser session for documented Brightspace read endpoints. It follows course-content links and public instructor resources on research.cs.queensu.ca, including the notebook repository identified by an onQ-linked Binder URL. Other external services are indexed for review. Closed/unreleased or inaccessible materials are reported, not bypassed. No grades, submissions, or feedback collection is intentionally implemented.

## Cloud publishing status

Cloud publication uses ChatGPT's browser project-source controls because there is no project-file upload connector available to this application. It remains gated until an actual two-generation test upload/replacement succeeds. Changing or unrecognized UI fails with **Action needed**.

Only content-derived filenames beginning with this application's course-specific prefix and recorded in the local ownership database can be replaced. New files are uploaded before any old managed files are removed. Existing user uploads and project instructions are never adopted or deleted. If capacity is insufficient, the run stops with old files intact. **Up to date** requires observing the uploaded filenames after reopening the project. This confirms source-list presence, not perfect model ingestion or answer quality.

The initial verification test uses tiny files prefixed `ONQ-VERIFICATION-`. If interrupted, it may leave a labeled test file; retry reconciles the filename. Do not mark publishing verified manually.

## Install on another Windows PC

Requirements: Windows 10/11, Python 3.11 or newer, Node.js LTS, Microsoft Edge, and activated Microsoft Office for PPTX/DOCX conversion.

Copy this application folder excluding `.venv`, `web/node_modules`, logs, and test artifacts. Run `install.ps1` in PowerShell. The installer rebuilds dependencies, creates the desktop shortcut, registers Windows sign-in startup, and opens the dashboard. No administrator access is required.

For a fresh library, export settings from the old dashboard and import them on the new computer, then sign in again. Settings exports contain course mappings and schedules but no credentials.

For a full transfer preserving versions and cloud file ownership:

1. Pause schedules and stop the old worker with `stop-worker.ps1`.
2. Copy the entire library folder to the new computer, preserving its structure.
3. Copy only `library.sqlite3` from the old `%LOCALAPPDATA%\onQ Library` to that folder on the new computer, while both workers are stopped. Do **not** copy `profiles` or session snapshots.
4. Before launching, run `.venv\Scripts\python.exe relocate.py "D:\your\onQ Library"` from the app folder. This validates that the copied originals exist before updating the path.
5. Start the new worker, reconnect onQ and ChatGPT, and verify cloud publishing there. Disable/remove the old worker's startup shortcut so only the new computer runs schedules.

Do not point the app at `.codex/.chatgpt-projects`, `sources`, or the original `queens` reference folder. Those are protected from use as managed-library destinations.

## Development and verification

Backend: FastAPI, Python, SQLite, Playwright, pypdf. Frontend: React, TypeScript, Vite. The HTTP listener binds only to `127.0.0.1`; mutating requests require the local dashboard header and matching browser origin. Archived HTML is served only as downloads.

```powershell
.venv\Scripts\python.exe -m pytest -q
cd web
npm.cmd run build
```

Tests cover immutable revisions, duplicate names/content, repeat-run idempotency, volume splitting and page indexes, history preservation after corrupt input, notebook nonexecution, archive hash checking, missing-source retention, DST scheduling, nested content listings, and cloud verification gating. Live source coverage and cloud publishing still require authenticated acceptance checks; passing offline tests alone is not evidence of those checks.

Logs: `%LOCALAPPDATA%\onQ Library\service.log`. Dashboard Activity shows recoverable per-stage failures. Source-control and distribution packages must exclude browser profiles and user archives.
