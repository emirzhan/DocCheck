# Contributing to DocCheck

Bug reports, tests, documentation, translations and code changes are welcome. Submit only material you have the right to contribute. Unless explicitly stated otherwise, contributions intentionally submitted for inclusion are covered by [Apache License, Version 2.0](LICENSE), section 5. No separate contributor agreement is required. This does not change any earlier agreements.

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

Keep author attribution. Mark files you have changed when redistributing a modified work. Include the [license](LICENSE) and [NOTICE](NOTICE) and preserve the relevant [third-party terms](THIRD_PARTY_NOTICES.md). Identify the source of any borrowed code, data, fonts or images in your pull request so reviewers can verify the permissions.
