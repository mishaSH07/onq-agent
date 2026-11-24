# Development handoff

Read AGENTS.md, README.md, and the latest PROGRESS.md checkpoint before working on this app.

The source tree is independent of the installed runtime. Existing configuration, course mappings, publication approvals, and journals are stored locally under the Windows user's app data. The archive root is configured in the dashboard.

Use temporary state and a separate library for tests. Do not commit browser profiles, session snapshots, logs, databases, course materials, or screenshots from live projects.

Before installing a new build, wait for the worker to become idle and stop it through its local shutdown action. Keep the previous package available for rollback. Preserve the operating-system worker lock and pending upload journal.

Run the relevant Python and Electron tests, build the frontend and Windows package, and record verified results in PROGRESS.md. Public checkpoints must omit personal paths and live project or document identifiers.
