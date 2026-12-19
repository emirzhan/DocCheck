# Contributing to DocCheck

Bug reports and feature discussions are welcome and need no contributor agreement. [PolyForm Internal Use License 1.0.0](LICENSE) provides for internal business use. It does not authorize publishing modified copies or distributing DocCheck. [GitHub's terms, section D](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#d-user-generated-content) separately cover viewing and forking within GitHub.

For code, documentation, test cases and translations, confirm that you have rights to prepare and submit the proposed material. The [CLA](CLA.md) grants rights from the contributor to the Owner. It does not grant the contributor permission to redistribute project code. If submitting a patch would require rights you do not have, discuss the idea first and [arrange permission](COMMERCIAL.md) before sharing it.

## Report an issue

Search [existing issues](https://github.com/emirzhan/DocCheck/issues) first. Include the DocCheck version, operating system, steps, expected result and observed result. For matching errors, specify the relevant period, synthetic file name, rule and expected decision. Use invented records and remove names, paths, credentials and metadata from logs and screenshots. For a suspected security issue, follow [SECURITY.md](SECURITY.md).

## Prepare a change

1. For an authorized contribution, branch from the current `main` in a suitable working copy. Keep one user-visible problem per change.
2. Follow the [developer guide](docs/developer-guide.md) to create an environment. Use fictional test data in temporary directories. Do not commit real documents, local databases, personal settings, tokens, build output or private signing keys.
3. Preserve offline use and the user's originals. If a matching rule changes, cover both a positive case and a case that must remain uncertain. If the interface changes, check Russian, Kazakh and English labels. Update the relevant guide and tests.
4. Check dependencies for licensing, redistribution and security implications. Give upstream links, versions and licenses for any new component. Keep attribution and third-party terms intact.
5. From the repository root in the activated environment, run `python -m ruff check .` and `python -m pytest`. Describe any skipped checks and how to reproduce your results.

## Submit and review

Open a pull request against `main`. Summarize the problem, behavior change, tests and remaining risks. Add a sanitized screenshot for visual changes. Follow the [code of conduct](CODE_OF_CONDUCT.md).

Each external author should read [CLA v1.0, section 5](CLA.md#5-recording-acceptance) and post its acceptance statement with the full submitted commit hash, obtainable with `git rev-parse HEAD`. Renew it for changes before merge. Do not send personal identification in a pull request.

Before merging, the maintainer checks authorship, the tested revision, employer and third-party rights, and whether the actual grants cover the planned licensing, including patents where relevant. Record the acceptance comment link, CLA version, submitter, commit hash and acknowledgement in the pull request. Retain any necessary signed documents privately. If an author declines or authority is unclear, do not merge the affected work.
