# Security reporting

## Pillow arithmetic advisory

[CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) affects the Pillow 13.0.0 build
dependency. DocCheck does not use ImageMath. Packaging excludes both the Python module and its native
extension. CI checks all pinned versions across operating systems, reports the advisory and rejects
references from application code, either module in a distribution or a reported fix left unapplied.
An environment installed from source still contains the upstream wheel. Do not use ImageMath on
untrusted input. Upgrade the pin when a patched wheel becomes available.

## Private reports

Report a security issue through [GitHub private vulnerability reporting](https://github.com/emirzhan/DocCheck/security/advisories/new) if available. If the form is unavailable, ask the repository owner for a private contact route in a new issue without posting the vulnerability, exploit or personal data.

Include the build version, platform, affected workflow, expected behavior and a minimal synthetic reproduction. Never upload client material, credentials, real paths or project backups. The most recent release is the maintenance target. There is no guaranteed response time. See the [security model](docs/security.md) and [privacy notice](PRIVACY.md).
