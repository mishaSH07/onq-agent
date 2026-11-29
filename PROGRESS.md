# Repository publication completed - November 29, 2026

- Baseline: `402dfdb`. GitHub Support confirmed removal of the old pull-request references and unreferenced commits. Remote ref inspection shows only the three cleaned branches; both sampled original commits are no longer available through the authenticated commits API.
- Re-ran Gitleaks over all branch and tag history: 46 commits scanned, no leaks found. The source tree matched the previously tested security package; no application code changed in this checkpoint.
- Made the working repository public and confirmed anonymous metadata access. The Windows checkout continues to push to the same repository URL.
- Replaced the old portfolio-copy pin with the working repository and updated the LinkedIn project attachment. Verified the saved destination after a fresh page load. The separate portfolio-copy repository remains intact pending the owner's deletion decision.
- This publication checkpoint did not operate the installed worker or verify live ChatGPT publishing. The separate browser-verification recovery remains unfinished.
- Branch cleanup from baseline `af4a183`: confirmed both former feature tips are ancestors of master with no unique commits, then removed `codex/resume-publishing` and `codex/verify-and-publish` locally and remotely using exact remote-tip leases. Verified master is the sole remaining branch. No application files changed; application tests were not needed for this ref-only cleanup.

# Security publication preparation - November 24, 2026

- Version 0.4.11 replaces personal seed destinations with example identifiers. Private evidence and machine-specific operational notes were removed from the tracked tree and preserved locally outside Git.
- Updated Electron, filelock, and the packaging dependency tree. Current npm audits and the installed-package pip-audit report no known vulnerabilities. Bandit reports only reviewed low-severity findings. See SECURITY.md for scope and limits.
- Validation passed 106 Python tests, four Electron tests, the frontend build, worker freeze, Windows packaging, and an isolated worker-lock exclusion check.
- The security package is staged at `release/security-publication/win-unpacked`. The existing live worker was not switched or interrupted for this publication task.
- Verified private-history backups are retained locally outside Git. After explicit approval, all three GitHub branches were replaced atomically using exact old-commit leases. The Windows checkout and local branches match the cleaned remote history. Gitleaks and an independent full-object privacy scan passed. The repository remains private pending GitHub Support cleanup of old pull-request references and cached copies.
