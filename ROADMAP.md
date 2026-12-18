# DocCheck roadmap

The [beta](CHANGELOG.md) focuses on monthly document checks on one computer. These priorities are proposals. Dates and platform availability depend on successful tests with representative files and installation environments.

## Before a stable release

- **Preserve a closed month.** Save the exact requirements and organizations used at close. Verify that later catalog edits leave the archived results unchanged.
- **Separate client checklists.** Support different requirements per organization and group within one project. Show why each requirement applies.
- **Improve date handling.** Track individual days and weeks within a month. Resolve conflicting dates explicitly and expand Kazakh date and document variants using independent evaluation sets.
- **Test packaging and recovery.** Exercise normal installation, upgrade, profile migration, interrupted writes, rollback and uninstall on clean machines. Record the exact platforms and build hashes tested.
- **Reduce long pauses.** Measure large sets of mixed PDFs, spreadsheets, photos and shared folders with real widget rendering. Reduce peak memory and time spent rebuilding a large snapshot.
- **Review security and licensing.** Revisit parser isolation, backup handling and redistribution notices. Obtain legal review of FUNRL and the contributor agreement for Kazakhstan and international distribution.

## Further work

- Add a version history for decisions and files that records what changed without copying document contents into SQLite.
- Improve OCR for rotated and multipage scans. Evaluate recognition and classification separately for each supported language.
- Add richer per-user matrix views and accessible keyboard workflows, tested with screen readers.
- Evaluate a real local Ollama deployment against the [documented safety checks](docs/extras.md). Keep model use optional and preserve manual control over every decision and message.

See the [known limitations](docs/limitations.md), [performance results](docs/performance.md) and [contribution guide](CONTRIBUTING.md). Please use fictional examples in feature requests.
