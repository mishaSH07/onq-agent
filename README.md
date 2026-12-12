# OnQ Agent

OnQ Agent is a Windows automation app for Queen's onQ. It collects course materials, preserves file revisions, builds searchable PDF and Markdown bundles, and can publish verified bundles to the ChatGPT Projects you assign. The agent runs on your computer, and the dashboard shows what each run collected, published, or needs you to review.

## Get started

Open **OnQ Agent** from the desktop shortcut or run `release\win-unpacked\OnQ Agent.exe`. Keep the entire `win-unpacked` folder together when moving the portable build.

1. Connect onQ and complete sign-in, MFA and any human verification yourself in the dedicated Chrome window. Use that window's menu to Exit before syncing.
2. Default project links are examples. Discover courses and select **Collect this course** for the ones you want the agent to track. **File Library** shows those courses. Deselecting a course keeps its archived materials on disk.
3. Confirm the saved ChatGPT Project URL for each course in its settings. In **Ready for ChatGPT → ChatGPT Publishing**, open dedicated Chrome to sign in to ChatGPT, then choose **Exit** from that dedicated Chrome window’s menu to release the profile.
4. Use **Sync all courses** or **Sync now** on a course to collect materials and stage its bundle. If the bundle already exists, use **Queue desktop agent** to stage it for the saved project.
5. For a new project, choose **Verify and publish** in **ChatGPT Publishing**. Review the course and exact URL, then confirm. The agent checks that Sources is empty and the staged bundle fits, uploads the course files, and verifies the exact inventory and each downloaded file. After verification, you can choose **Publish after sync**.
6. Review **Activity** for sync results and **Ready for ChatGPT** for the current local and verified project releases.

## Scheduled runs and the Windows tray

By default, the agent checks enabled courses at **7 p.m. Toronto time**. Use **Automations** to adjust the schedule or pause it. Courses can have their own schedules. Manual sync remains available while schedules are paused.

The agent starts in the Windows system tray at sign-in. Closing the dashboard hides it. Double-click the tray icon or choose **Open OnQ Agent** from its menu to bring it back. The dashboard opens to **Activity** after a scheduled batch finishes, including when the run needs attention.

While the batch runs, the worker opens or reuses dedicated Chrome windows and pages as needed. It opens onQ for collection and opens ChatGPT when there is a staged release to publish to an eligible project. Chrome uses separate persistent local profiles for onQ and ChatGPT. The worker checkpoints encrypted session cookies after successful authentication checks and at graceful shutdown. Expired sessions, visible CAPTCHA challenges and MFA prompts stop the affected collection or publishing attempt and appear in Activity. A scheduled batch opens Activity and requests a Windows notification when manual authentication is needed. Publishing challenges pause further publishing attempts while remaining courses can still collect. Use Reconnect onQ or Open dedicated Chrome to authenticate yourself, exit that sign-in window, then retry Sync or Resume publishing. Existing originals and staged releases remain available; unchanged originals are not duplicated. Session retention is subject to the service's expiry, revocation and verification policies; a saved profile cannot guarantee unattended authentication after a restart. The computer must be awake and the worker running. After sleep or shutdown, the worker can catch up on a missed run when it becomes available.

## Publishing and recovery

- After using **Open dedicated Chrome** to sign in, choose **Exit** from that dedicated Chrome window's menu so the app can use its saved profile. Once publishing starts, leave the Chrome window opened by the worker running until the batch finishes. If it is closed, retry publishing to open a fresh session; ChatGPT may request human verification again.
- If Sources already contains files, use **Manual upload** for that project or save an empty project link and stage the bundle again. Changing the saved destination resets verification and the automatic publishing setting.
- After an interruption, retry **Verify and publish** for the same staged bundle. The agent checks its upload journal and downloads files left by that attempt before it continues. If a previous upload cannot be confirmed, check Sources and follow the action shown in the dashboard.
- **Resume publishing** sends already staged, current releases for eligible courses. It processes one course at a time and skips verified releases. After reconnecting ChatGPT, click it to publish pending bundles without collecting again.
- If a replacement upload is still pending, **Review pending upload** lets you confirm one retry for the exact saved project and filename. The agent checks the inventory, ownership, backups, and downloaded bytes of files already uploaded from that staged bundle, then continues its remaining files. If the pending file has appeared, it verifies its bytes instead of uploading it again. Unrelated files, missing verified siblings, and changed bytes block the retry.
- **Publish now** runs publishing for an individual eligible course. **Publish after sync** lets scheduled and manual syncs publish new releases automatically.
- **Review pending removal** checks a still-present original file against its preserved backup and the exact project inventory. Additional originals restored after an earlier attempt must have saved app ownership, intact backups, and matching downloaded bytes. After reviewing the course, project, and filename, **Confirm recovery and publish** authorizes a fresh replacement attempt bound to that inventory. The app repeats those checks and retains the earlier journal and backup. Unrecognized files, missing originals, or changed bytes require manual review.
- The agent verifies the project destination, file and storage limits, final Sources inventory, and downloaded file bytes. It only removes verified app-owned files and keeps rollback copies. If the result of an upload or removal is uncertain, it checks its journal and the project before proceeding.
- The manual fallback is **Ready for ChatGPT → Manual upload**. Prepare the files, open the upload folder and project, and confirm the uploads you completed. Manual confirmations are shown separately from verified releases.

## Local files and privacy

New originals use their Toronto collection time in the filename. Every successful sync creates a fresh bundle release, and all of its ChatGPT files use the course code and that release's Toronto date and time, such as `CISC235-11-24-2026-7.05AM-master.md`. Unchanged files receive the same fresh release timestamp. Releases within the same minute use a numbered suffix when needed. Retrying or repairing the same staged release keeps its filenames so unfinished uploads remain recoverable. The date describes the bundle refresh, even when the source contents are unchanged.

The default archive is the Windows Documents folder under `onQ Library`. Existing installs keep their configured archive and their metadata, run history, and dedicated Chrome profiles in `%LOCALAPPDATA%\onQ Library`. The older folder name is retained for compatibility. The package and dashboard use the OnQ Agent name.

- **Originals** stores immutable revisions, retrieval dates, and source URLs.
- **Project Bundles** stores PDF and Markdown releases with a source inventory and page mappings.
- **Current Bundles** contains permanent, readable course folders with the exact compact PDF/Markdown filenames and bytes prepared for ChatGPT Sources. Sync and build refresh them before browser publishing; startup reconciles existing releases, including disabled courses, without collection. Pin these course folders in Explorer. Completed courses keep their latest files. Metadata and recovery copies stay outside these folders.
- **Harness Queue** stores staged publishing snapshots. **Upload Queue** stores copies prepared for manual upload.
- **Converted** caches Office-derived PDFs. Word and PowerPoint conversion uses installed Office with macros disabled. Notebook and code content is exported as text.

Current folder replacement verifies complete copies before swapping directories. Failed collection or generation keeps the previous files; interrupted replacement recovers at startup. Windows can briefly report the path unavailable during the two directory renames. Unrelated files are preserved; an edited managed file or a conflicting user filename blocks replacement for review. Copies deliberately isolate editable upload files from immutable archives and work with OneDrive without requiring links. If unrelated files were copied during replacement, additional recovery copies remain under `_current-bundles`, outside the upload view. Keep user documents elsewhere if you want the visible folder to contain only upload files.

The collector uses the authenticated onQ session for course-content reads. It reports unavailable materials and external resources in coverage notes. Dedicated Chrome session snapshots are encrypted for the Windows user using DPAPI. The local service binds to loopback and restricts mutations to the local dashboard.

## Install, upgrade, or move

The portable build requires Windows x64 and installed Chrome. Office is needed for Word and PowerPoint conversion. To build and install from source, use `install.ps1` with Python 3.11+ and Node.js LTS installed. It builds the app and creates the desktop and Windows sign-in shortcuts. To upgrade an existing installation, wait for the worker to become idle, exit the dashboard or tray app, and run `stop-worker.ps1` before building or starting the new version.

For a new archive on another computer, export and import settings, then reconnect onQ and ChatGPT. To preserve versions and publication history, stop both workers, copy the archive structure and a consistent copy of `library.sqlite3`, then run `relocate.py` with the copied archive path before starting the destination worker. See the [handoff notes](HANDOFF.md) for the state layout. Reconnect in dedicated Chrome on the destination machine and run schedules on one machine at a time.

## Development

The worker uses Python, FastAPI, SQLite, Playwright, and pypdf. The dashboard uses React, TypeScript, Vite, and Electron.

```powershell
.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix desktop test
.\build-desktop.ps1
```

See [PROGRESS.md](PROGRESS.md) for the latest test and live publishing evidence. Worker logs are under `%LOCALAPPDATA%\onQ Library\service.log`.
