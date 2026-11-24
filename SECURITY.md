# Security

OnQ Agent runs a loopback-only worker on the user's computer. Course archives, configuration databases, dedicated Chrome profiles, encrypted session snapshots, and live publishing journals belong in local storage and are excluded from Git.

## Publication audit

The November 24, 2026 audit covered the tracked source and Git history, Python runtime/build packages, both JavaScript lockfiles, Python static analysis, local request protections, archive path handling, browser profile separation, and worker-lock exclusion.

- Gitleaks found no credential leaks in the original history. Additional privacy checks identified personal project links, Drive links, local paths, and operational evidence that require history cleanup before public visibility.
- Electron was updated to 45.4.1, filelock to 4.3.1, and the packaging dependency tree uses minimatch 11.0.9. npm audit reports zero known vulnerabilities for both lockfiles. pip-audit reports zero known vulnerabilities in the audited installed Python package set.
- Bandit reported 13 low-severity findings. Manual review covered the explicit executable launches without shell interpolation, archive-root checks, validated HTTPS project destinations, and expected handling of browser-session and Office cleanup errors. No medium- or high-severity Bandit findings were reported.
- The revised app passed 106 Python tests, four Electron tests, frontend compilation, worker freezing, and Windows x64 packaging. An isolated lock check confirmed that a second worker cannot acquire a held worker lock.
- Rewriting Git branches does not remove GitHub pull-request references or cached copies. GitHub Support cleanup is required before making the original repository public.

Scanner results describe the versions and advisories available on the audit date. Recheck dependencies before future releases. This audit is not a guarantee against every vulnerability.

## Reporting

Use the repository's Security tab for a private report when that feature is available. Omit credentials, browser cookies, session snapshots, live project identifiers, private course files, and local databases from public issues.

## Before committing

Keep runtime state and real project data outside the repository. Configure personal course and project destinations through the local app. Seed destinations in source are examples. Run Gitleaks with this repository's configuration before publishing changes.
