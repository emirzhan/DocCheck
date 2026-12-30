![DocCheck, an offline desktop application for checking document completeness](assets/banner.svg)

[English](README.md) · [Русский](README.ru.md) · [Қазақша](README.kk.md) · [User guide in Russian](docs/user-guide.md)

# DocCheck

**Always know which documents are missing.** DocCheck checks a folder of client files against a checklist for a reporting month. It shows which requirements are met, which files need a closer look and what to request from each client.

[![DocCheck v1.0.0](assets/version.svg)](docs/release.md) [![Desktop builds](https://github.com/emirzhan/DocCheck/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/emirzhan/DocCheck/actions/workflows/build.yml) [![Windows, Linux, macOS](assets/platforms.svg)](docs/installation.md) [![Apache License, Version 2.0](assets/license.svg)](LICENSE)

Free and open source · English, Russian and Kazakh

**[Download](https://github.com/emirzhan/DocCheck/releases)** · [Release notes](docs/release.md) · [Upgrade guide](docs/installation.md#обновление-и-удаление)

![Overview showing 21 of 30 requirements fulfilled in the built-in demo](screenshots/en-home.png)

## Try it with fictional data

Choose **Explore demo** on first launch. The November 2026 project covers six companies and five document types. Open **Matrix** and select the delivery note for ТОО «Альфа». The file belongs to October. The company also sent a second copy of the same work completion certificate. Only three of its five requirements are met.

Open **Reminders** to see what you would ask for. The draft includes the November delivery note and payroll register. The second certificate counts only once. No message is sent automatically.

[Matrix](screenshots/ru-matrix.png) · [Documents](screenshots/ru-documents.png) · [Drafts](screenshots/ru-reminders.png) · [Reports](screenshots/ru-reports.png) · [All screenshots](screenshots/)

## Install

Find **v1.0.0** on the [releases page](https://github.com/emirzhan/DocCheck/releases). Under **Assets**, choose your platform's package and `SHA256SUMS.txt`. Before upgrading, back up your projects and original documents separately, then close DocCheck.

**Windows 10/11 x64** requires the latest [Microsoft Visual C++ v14 Redistributable for x64](https://aka.ms/vc14/vc_redist.x64.exe) on each computer, including for portable use. Install or update it separately if needed. DocCheck includes Python and the Windows OCR engine and models. Local checks work offline.

| Package | How to start |
| --- | --- |
| `DocCheck-Setup-Windows-x64.exe` | Run the installer for the same Windows user. Launch DocCheck from Start. |
| `DocCheck-Portable-Windows-x64.zip` | Extract to a new writable folder. On upgrade, copy only the old `data` folder beside the new `portable.flag`. Run `DocCheck.exe`. |
| `DocCheck-Linux.AppImage` | On compatible x86-64 Linux desktops, run `chmod u+x DocCheck-Linux.AppImage`, then `./DocCheck-Linux.AppImage`. |
| `DocCheck-macOS.dmg` | On Apple Silicon, open the image and copy DocCheck to Applications. |

Install [Tesseract and its language packs](docs/ocr.md) separately for OCR on Linux and macOS. The packages lack a trusted publisher signature. Before running a download, compare its SHA-256 with `SHA256SUMS.txt` from the same release. On Windows, use `Get-FileHash .\DocCheck-Setup-Windows-x64.exe -Algorithm SHA256`. See [installation](docs/installation.md) and [troubleshooting](docs/troubleshooting.md).

## Check your first month

1. Select **New project** and choose the reporting month. Add clients under **Organizations** or import XLSX, XLS or CSV. Review the sheet, header row and column mapping.
2. Open **Templates** and apply a starting list, then edit **Requirements**. The 14 examples cover accounting, HR, suppliers and other workflows. Verify the rules and deadlines for your organization.
3. Drop files or folders onto the window. **Run check** scans connected locations, including subfolders. Press `F5` to check again.
4. Inspect **Needs review**. Compare the text, organization, period and matching reasons. Confirm, correct or reject the assignment. Open **Matrix** with `Ctrl+M` and search with `Ctrl+F`.
5. Use **Reports** to export XLSX, PDF, CSV, DOCX or JSON. Refresh the scan before preparing reminders. Review each draft before copying it, saving EML or opening a mail client.

| Task | Manual folder check | DocCheck |
| --- | --- | --- |
| Find gaps | Compare filenames with a spreadsheet | Inspect requirements by organization and month |
| Resolve conflicting dates | Open each file and compare dates | Review flagged files and matching evidence |
| Check copies | Compare names or file sizes | Separate exact SHA-256 matches from possible repeats |
| Follow up | Edit a client list by hand | Regenerate a draft from outstanding requirements |

DocCheck reads PDF, DOCX, XLSX, XLS, CSV, XML, TXT, JPEG, PNG, TIFF and WebP, including supported entries in ZIP files. Local OCR uses Tesseract. Optional periodic scans run while the application is open. Sorting creates copies after a preview and confirmation.

## Privacy and limitations

No account, subscription, paid API, analytics or internet connection is required for local checks. Projects use a local SQLite database containing paths, identifiers, digests and decisions. Protect the project directory. Reports and EML files can contain sensitive data. Back up the database and original documents separately.

Matching scores are heuristic. Verify ambiguous results and OCR. DocCheck applies a shared requirements list within each project, uses monthly reporting periods and limits processing of large files, archives and scans. The optional Ollama assistant requires a trusted local server and explicit confirmation before sharing an excerpt with that server. See [privacy](PRIVACY.md), [security](docs/security.md) and [known limitations](docs/limitations.md).

## FAQ

**How is completeness calculated?** Divide the number of fulfilled mandatory requirements by the total number of mandatory requirements. In the demo, 21 of 30 gives 70%. Optional items do not reduce the score. A duplicate cannot satisfy a second requirement.

**Can I use it offline?** Yes. Local files, reports and drafts work offline. Access to a network folder and sending email depend on your own environment.

**Can an accounting firm use DocCheck?** Yes. You can use it in a business, modify it and distribute original or modified copies, including commercially, under the license terms below.

**Does a backup include my client files?** A `.dcbackup` file saves the database, settings and decisions. Keep a separate copy of the original files and exported reports.

**Can my team work on one project simultaneously?** A database supports one active DocCheck instance. Different users can check the same source folder with separate local databases. Their decisions do not sync.

## License

DocCheck's original code is licensed under the [Apache License, Version 2.0](LICENSE) ([official text](https://www.apache.org/licenses/LICENSE-2.0), SPDX `Apache-2.0`). When redistributing, provide the license and mark modified files. Retain applicable notices in distributed source and reproduce the relevant credits from [NOTICE](NOTICE) in derivative works as described in section 4.

[Third-party components](THIRD_PARTY_NOTICES.md) carry their own licenses, including the rights to access and replace LGPL libraries. Read the license and notices offline on the welcome screen or under **Settings → About**. See [copyright](COPYRIGHT.md) and the [dependency audit](docs/dependency-audit.md).

## Documentation and development

DocCheck uses Python 3.13, PySide6, SQLite and PyInstaller. From a checkout of [emirzhan/DocCheck](https://github.com/emirzhan/DocCheck), run the following in an activated Python 3.13 virtual environment.

```sh
python -m pip install -r requirements-dev.txt
python src/main.py
python -m pytest
```

Use the [developer guide](docs/developer-guide.md#package-on-the-target-os) to build on Windows, Linux or macOS. Platform downloads include a separate CycloneDX inventory and a ZIP of license notices. Raise a [bug or feature request](https://github.com/emirzhan/DocCheck/issues) with fictional examples only.

- [Requirements](docs/requirements.md) · [Architecture](docs/architecture.md) · [Database](docs/database.md) · [Developer guide](docs/developer-guide.md)
- [Classification](docs/classification-algorithm.md) · [OCR](docs/ocr.md) · [Import, export and drafts](docs/exchange.md) · [Sorting and Ollama](docs/extras.md)
- [Testing](docs/testing.md) · [Classification metrics](docs/metrics.md) · [Performance](docs/performance.md)
- [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Project status](PROJECT_STATUS.md) · [Report a security issue](SECURITY.md)
- [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [License notes in Russian](LICENSE.ru.md) · [License notes in Kazakh](LICENSE.kk.md)

© 2026 emirzhan
