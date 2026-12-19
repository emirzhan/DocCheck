![DocCheck, an offline desktop application for checking document completeness](assets/banner.svg)

[English](README.md) · [Русский](README.ru.md) · [Қазақша](README.kk.md) · [Releases](https://github.com/emirzhan/DocCheck/releases) · [User guide in Russian](docs/user-guide.md)

# DocCheck

**Always know which documents are missing.** DocCheck checks a folder of client files against a checklist for a reporting month. It shows which requirements are met, which files need a closer look and what to request from each client.

[![PolyForm Internal Use License 1.0.0](assets/license.svg)](LICENSE)

Free for internal business use · Source Available · English, Russian and Kazakh

Published prerelease **[v0.9.0-beta.1](https://github.com/emirzhan/DocCheck/releases/tag/v0.9.0-beta.1)** uses its own [license](https://github.com/emirzhan/DocCheck/blob/v0.9.0-beta.1/LICENSE). The terms for the current source do not replace those terms.

![Overview showing 21 of 30 requirements fulfilled in the built-in demo](screenshots/en-home.png)

## Try it with fictional data

Choose **Explore demo** on first launch. The November 2026 project covers six companies and five document types. Open **Matrix** and select the delivery note for ТОО «Альфа». The file belongs to October. The company also sent a second copy of the same work completion certificate. Only three of its five requirements are met.

Open **Reminders** to see what you would ask for. The draft includes the November delivery note and payroll register. The second certificate counts only once. No message is sent automatically.

[Matrix](screenshots/ru-matrix.png) · [Documents](screenshots/ru-documents.png) · [Drafts](screenshots/ru-reminders.png) · [Reports](screenshots/ru-reports.png) · [All screenshots](screenshots/)

## Install

Open the [release page](https://github.com/emirzhan/DocCheck/releases). Choose a package listed under **Assets** for your platform. Package availability can vary by release. GitHub's source archives are for development.

| Package | How to start |
| --- | --- |
| `DocCheck-Setup-Windows-x64.exe` | Run the installer for the current user. Launch DocCheck from Start. |
| `DocCheck-Portable-Windows-x64.zip` | Extract the whole folder to a writable location. Run `DocCheck.exe`. Keep the `data` folder and `portable.flag` together when moving it. |
| `DocCheck-Linux.AppImage` | Make the file executable and run it on a compatible Linux system. |
| `DocCheck-macOS.dmg` | Open the disk image and copy DocCheck to Applications. |

Windows x64 is the primary target. Prebuilt packages include the application runtime. The Windows binaries are unsigned. Before running a download, compare its SHA-256 with `SHA256SUMS.txt` from the same release. On Windows, use `Get-FileHash .\DocCheck-Setup-Windows-x64.exe -Algorithm SHA256`. See [installation](docs/installation.md) and [troubleshooting](docs/troubleshooting.md).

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

## Privacy and beta limitations

No account, subscription, paid API, analytics or internet connection is required for local checks. Projects use a local SQLite database containing paths, identifiers, digests and decisions. Protect the project directory. Reports and EML files can contain sensitive data. Back up the database and original documents separately.

Matching scores are heuristic. Verify ambiguous results and OCR. The beta applies a shared requirements list within each project, uses monthly reporting periods and limits processing of large files, archives and scans. The optional Ollama assistant requires a trusted local server and explicit confirmation before sharing an excerpt with that server. See [privacy](PRIVACY.md), [security](docs/security.md) and [known limitations](docs/limitations.md).

## FAQ

**How is completeness calculated?** The numerator counts fulfilled mandatory requirements. Optional items do not reduce the score. A duplicate cannot satisfy a second requirement.

**Can I use it offline?** Yes. Local files, reports and drafts work offline. Access to a network folder and sending email depend on your own environment.

**Can an accounting firm use DocCheck?** A firm can use and modify DocCheck free of charge for its internal business operations. Checking files in the firm's own workflow is one example. Offering clients a copy or access to the software falls outside that permission.

## License

The current source is available under the [PolyForm Internal Use License 1.0.0](LICENSE) ([official text](https://polyformproject.org/licenses/internal-use/1.0.0)). It permits internal business use by you and your company, including changes and new works for that purpose. It does not grant blanket permission for personal, educational or research use.

Redistribution of original or modified copies is prohibited, including free distribution. The license does not permit sublicensing, transferring your license, reselling DocCheck or providing it to others as a hosted service. For uses outside the grant, see [separate permissions](COMMERCIAL.md). [Third-party components](THIRD_PARTY_NOTICES.md) retain their own terms.

The project uses the local SPDX reference `LicenseRef-PolyForm-Internal-Use-1.0.0`. See [copyright and attribution](COPYRIGHT.md).

## Documentation and development

DocCheck uses Python 3.13, PySide6, SQLite and PyInstaller. From a checkout of [emirzhan/DocCheck](https://github.com/emirzhan/DocCheck), run the following in an activated Python 3.13 virtual environment.

```sh
python -m pip install -r requirements-dev.txt
python src/main.py
python -m pytest
```

- [Requirements](docs/requirements.md) · [Architecture](docs/architecture.md) · [Database](docs/database.md) · [Developer guide](docs/developer-guide.md)
- [Classification](docs/classification-algorithm.md) · [OCR](docs/ocr.md) · [Import, export and drafts](docs/exchange.md) · [Sorting and Ollama](docs/extras.md)
- [Testing](docs/testing.md) · [Classification metrics](docs/metrics.md) · [Performance](docs/performance.md) · [Alternative tools](docs/competitor-analysis.md)
- [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Project status](PROJECT_STATUS.md) · [Report a security issue](SECURITY.md)
- [Contributing](CONTRIBUTING.md) · [Contributor agreement](CLA.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [License notes in Russian](LICENSE.ru.md) · [License notes in Kazakh](LICENSE.kk.md)

© 2026 emirzhan
