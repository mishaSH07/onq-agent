# Security publication preparation - November 24, 2026

- Version 0.4.11 replaces personal seed destinations with example identifiers. Private evidence and machine-specific operational notes were removed from the tracked tree and preserved locally outside Git.
- Updated Electron, filelock, and the packaging dependency tree. Current npm audits and the installed-package pip-audit report no known vulnerabilities. Bandit reports only reviewed low-severity findings. See SECURITY.md for scope and limits.
- Validation passed 106 Python tests, four Electron tests, the frontend build, worker freeze, Windows packaging, and an isolated worker-lock exclusion check.
- The security package is staged at `release/security-publication/win-unpacked`. The existing live worker was not switched or interrupted for this publication task.
- A verified private-history bundle is retained locally outside Git. Cleaned branch history is being prepared and scanned separately. The GitHub repository remains private pending approval of the history replacement and removal of cached pull-request references through GitHub Support.
