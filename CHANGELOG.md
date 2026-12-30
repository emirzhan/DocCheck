# Changelog

## 1.0.0

DocCheck checks the completeness of monthly document sets on a single computer. See the [release notes](docs/release.md) for installation instructions and [GitHub Releases](https://github.com/emirzhan/DocCheck/releases) for packages and SHA-256 checksums.

### Document review

- Create local SQLite projects, add organizations and import client lists from XLSX, XLS or CSV. Choose from 14 editable templates.
- Scan folders, ZIP archives, text, images and office documents. Use local OCR for scans. Review evidence for the proposed organization, document type and reporting period.
- Identify exact duplicates, possible repeats, expired documents and missing items. Filter the matrix by client or requirement and record manual decisions.
- Export XLSX, PDF, CSV, DOCX and JSON reports. Generate drafts for individual clients and save EML files for review.

### Reliability and packaging

- Read UTF-8 and UTF-16 text across buffer boundaries and isolate unreadable entries in damaged archives.
- Roll back cancelled scans, validate database snapshots and avoid sorting the document list twice.
- Keep reminder drafts intact during refreshes. Validate placeholders before saving templates.
- Audit every platform pin and verify the frozen modules inside packages. See the [Pillow advisory](SECURITY.md).

### Desktop and distribution

- English, Russian and Kazakh interfaces, dark and light themes, display scaling and a built-in demonstration project.
- Optional periodic scans, previewed file copies and password-protected database backups. Original documents stay outside the backup.
- Windows x64 installer and portable ZIP with built-in OCR. Both use the system Visual C++ v14 runtime. Linux x86-64 AppImage and macOS Apple Silicon DMG support a separately installed Tesseract.
- Offline access to the [Apache License, Version 2.0](LICENSE), [NOTICE](NOTICE) and [third-party licenses](THIRD_PARTY_NOTICES.md). Platform-specific CycloneDX inventories, notices and library sources accompany the packages.

See [testing](docs/testing.md), [known limitations](docs/limitations.md) and [planned work](ROADMAP.md).
