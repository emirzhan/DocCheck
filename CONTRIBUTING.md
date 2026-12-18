# Contributing to DocCheck

Bug reports, test cases, translations, documentation and code are welcome. The [public license](LICENSE) permits forks and free redistribution. A contribution intended for inclusion in the official project also needs the [Contributor License Agreement](CLA.md), which allows separate commercial licensing. Simply reporting a problem or discussing a feature does not require accepting the CLA.

## Report an issue

Search [existing issues](https://github.com/emirzhan/DocCheck/issues) first. Include the DocCheck version, operating system, steps, expected result and observed result. For matching errors, specify the relevant period, synthetic file name, rule and expected decision. Use invented records and remove names, paths, credentials and metadata from logs and screenshots. For a suspected security issue, follow [SECURITY.md](SECURITY.md).

## Prepare a change

1. Fork the repository and branch from the current `main`. Keep one user-visible problem per change.
2. Follow the [developer guide](docs/developer-guide.md) to create an environment. Use fictional test data in temporary directories. Do not commit real documents, local databases, personal settings, tokens, build output or private signing keys.
3. Preserve offline use and the user's originals. If a matching rule changes, cover both a positive case and a case that must remain uncertain. If the interface changes, check Russian, Kazakh and English labels. Update the relevant guide and tests.
4. Check dependencies for licensing, redistribution and security implications. Give upstream links, versions and licenses for any new component. Keep attribution and third-party terms intact.
5. From the repository root in the activated environment, run `python -m ruff check .` and `python -m pytest`. Describe any skipped checks and how to reproduce your results.

## Submit and review

Open a pull request against `main`. Summarize the problem, behavior change, tests and remaining risks. Add a sanitized screenshot for visual changes. Follow the [code of conduct](CODE_OF_CONDUCT.md).

Each external author should read [CLA v1.0, section 5](CLA.md#5-recording-acceptance) and post its acceptance statement with the full submitted commit hash, obtainable with `git rev-parse HEAD`. Renew it for changes before merge. Do not send personal identification in a pull request.

Before merging, the maintainer checks authorship, permissions, any employer or third-party rights and the tested revision. Record the acceptance comment link, CLA version, submitter, commit hash and acknowledgement in the pull request. Retain any necessary signed documents privately. If an author declines or authority is unclear, do not merge the affected work. The author can still maintain a fork on the public terms.
