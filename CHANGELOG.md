# Changelog

## Unreleased

The current source uses [PolyForm Internal Use License 1.0.0](LICENSE). Internal business use is free under its terms. The license provides no distribution rights. The change leaves existing grants for earlier versions intact. Local builds display the suffix `+polyform` to distinguish them from the released beta.

## 0.9.0-beta.1 · 2026-12-19

First preview of the local monthly document review workflow. See [release assets](https://github.com/emirzhan/DocCheck/releases/tag/v0.9.0-beta.1) for available platform packages.

### Added

- Desktop workspace with Russian, Kazakh and English interfaces, display scaling, light and dark themes and a fictional November 2026 demo.
- Local SQLite projects, reporting periods, organizations, editable requirements, 14 starter templates and spreadsheet imports with column mapping.
- Recursive file discovery, incremental rescans, bounded ZIP handling, local OCR and matching by filenames, folders, identifiers, dates, text and user rules.
- Separate exact and possible duplicate flags, expiry checks, previews, manual decisions, an interactive completeness matrix and a dashboard.
- Twelve report views, exports to XLSX, PDF, CSV, DOCX and JSON, personalized drafts and EML files.
- Optional periodic scans, confirmed copy plans, local database backups with optional password protection and experimental local Ollama assistance.

### Preview limitations

- Requirements are shared by the organizations and periods of a project. Daily and weekly checks count files within a month.
- Scores are heuristic. Ambiguous matches, OCR output and draft messages need human review.
- Original documents remain outside the database backup. The working database and exported reports are unencrypted.
- Packages are unsigned. Consult the [test record](docs/testing.md) and [known limitations](docs/limitations.md) before using the preview with business records.

This preview was released under [FUNRL v1.0](https://github.com/emirzhan/DocCheck/blob/v0.9.0-beta.1/LICENSE). See the [third-party notices for that release](https://github.com/emirzhan/DocCheck/blob/v0.9.0-beta.1/THIRD_PARTY_NOTICES.md).
