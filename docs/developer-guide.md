# Developer guide

DocCheck is a native Python 3.13 desktop application. Its normal workflow runs in a single process with a local SQLite database. No web server, API key or account is needed. Start with the [architecture](architecture.md), [data model](database.md) and [contribution process](../CONTRIBUTING.md).

## Set up a checkout

Use 64-bit CPython 3.13 on the target platform. On Windows, install or update the [Microsoft Visual C++ v14 Redistributable for x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) separately. From the repository root, create an isolated environment. Install the pinned [development dependencies](../requirements-dev.txt), which include the [runtime set](../requirements.txt). The following commands use PowerShell on Windows and do not require activating the virtual environment.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe src/main.py
```

On Linux or macOS, use the corresponding Python 3.13 interpreter. A graphical session and the platform libraries required by Qt are needed for an interactive launch.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python src/main.py
```

The commands below use `python` from that environment. On Windows, substitute `.\.venv\Scripts\python.exe` or activate with `.\.venv\Scripts\Activate.ps1`. Running the ordinary entry point uses the local DocCheck profile. For an isolated first check, use `--smoke` instead. Code under `src/` imports the package directly. Tests use the `pythonpath` entry in [pyproject.toml](../pyproject.toml).

### OCR

On Windows, run `python scripts/models.py .venv/tessdata` from the repository root to fetch the pinned English, Kazakh, Russian and orientation models. The script checks their SHA-256 digests. For a virtual environment at another path, place them under its `tessdata` directory. On Linux or macOS, install a local Tesseract executable and language packs for OCR. See [OCR setup](ocr.md). Text-based checks work without the models. The desktop application never runs the download script.

## Navigate the code

| Area | Entry points |
| --- | --- |
| Startup and profile selection | [main.py](../src/main.py), [app.py](../src/doccheck/app.py) |
| Windows, navigation, tables and forms | [widgets.py](../src/doccheck/widgets.py), [pages.py](../src/doccheck/pages.py), [forms.py](../src/doccheck/forms.py) |
| Transactions, snapshots, backups and completeness | [store.py](../src/doccheck/store.py) |
| Bounded reads, OCR, PDF rendering and extraction | [readers.py](../src/doccheck/readers.py) |
| Matching and duplicate flags | [engine.py](../src/doccheck/engine.py), [algorithm](classification-algorithm.md) |
| Spreadsheet imports, reports and drafts | [exchange.py](../src/doccheck/exchange.py), [exchange_i18n.py](../src/doccheck/exchange_i18n.py), [data exchange](exchange.md) |
| Opt-in copy plans and local model requests | [extras.py](../src/doccheck/extras.py), [operating limits](extras.md) |
| Synthetic projects and editable lists | [demo.py](../src/doccheck/demo.py), [templates](../templates/), [locales](../locales/) |

A scan runs in a worker with its own `Store` connection. Keep Qt widgets and their state on the main thread. The scan callback reports progress and can stop processing before the snapshot is committed. Preserve the separation between matching evidence and a user's decision. Test both the initial scan and a repeat after changing the inputs.

For a template change, update the corresponding files under `templates/`. Keep the first accounting list aligned with `demo.generate` and the expected test counts. For UI changes, check all three locale files. Report headings, spreadsheet aliases and message wording live in `exchange_i18n.py`. An exported organization or requirements table must import successfully with the same headings. Folder mapping is deliberately manual.

## Run checks

For headless execution set `QT_QPA_PLATFORM=offscreen` before starting Qt. Match the packaged spreadsheet backend by setting `OPENPYXL_LXML=False`. In PowerShell run

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:OPENPYXL_LXML = 'False'
python -m ruff check src tests scripts
python -m pytest -q -rs
python src/main.py --smoke
```

In a POSIX shell use `export QT_QPA_PLATFORM=offscreen OPENPYXL_LXML=False` before the same Python commands. Start a fresh shell for interactive desktop work. Headless Linux still needs Qt system libraries and fonts with Cyrillic and Kazakh glyphs. The Linux CI installation step is in [build.yml](../.github/workflows/build.yml).

- `python -m pytest tests/test_desktop.py -q` exercises the real Qt workflow against temporary data.
- `python -m pytest tests/test_storage.py -q` covers snapshots, cancellation, transactions, duplicate handling and restore.
- `python scripts/metrics.py` evaluates synthetic matching cases. See [metrics](metrics.md) for the label definition. Keep the evaluation examples independent of rule tuning.
- `python scripts/benchmark.py --sizes 100 1000` runs a short on-disk test. Omitting the size list processes up to 100,000 files. See [performance](performance.md).
- `python scripts/screenshots.py` regenerates tracked screenshots and the PNG and ICO assets using temporary demo projects. Inspect the changes before committing them.

Keep test materials fictional. Never attach a user database, scanned documents or a complete local profile to an issue. See [test coverage](testing.md) and review the CI logs for your exact revision.

## Package on the target OS

DocCheck's original code is available under the [Apache License, Version 2.0](../LICENSE) (SPDX `Apache-2.0`). You can build and redistribute it under the license, including commercially. For a redistributed build, supply the license, mark modified files and preserve applicable attribution and [NOTICE](../NOTICE) information as described in section 4. Review the [separate licenses](../THIRD_PARTY_NOTICES.md) for the exact libraries and assets in your packages. Provide access to corresponding source where required, and preserve the rights to replace or relink LGPL libraries.

Use a clean checkout or a disposable build directory. PyInstaller's `--noconfirm` build replaces previous output under `dist/DocCheck`. Keep real portable data outside that tree. Generate the Windows OCR models before packaging.

```sh
python scripts/build.py
```

The [bundle specification](../scripts/DocCheck.spec) collects translations, templates, icons, license notices and replaceable libraries. [scripts/notices.py](../scripts/notices.py) reads installed wheel metadata. Windows builds also fetch and verify the libiconv source and recipe. [Bundle checks](../scripts/check_bundle.py) verify the license, notices, excluded libraries and Windows resources. Linux builds use OS libraries where available. The AppImage needs compatible native dependencies on the target system.

**Windows x64.** Install NSIS 3.10 with Modern UI 2. Run `python scripts/windows.py`. If the NSIS compiler is outside its default location, pass the full path to `makensis.exe` as the first argument. The script checks the extracted portable ZIP, two installations to the same temporary target, startup, removal and clean reinstallation. The `/TEST` option skips Start menu and registry integration during this exercise. Check normal shortcuts and uninstall registration separately on a test account.

The default upgrade test uses a synthetic installation directory and checks that unrelated data survives. To test an actual upgrade with a compatible official installer, use `python scripts/windows.py --upgrade-from PATH`, replacing `PATH` with the installer path. The script checks the expected SHA-256 before executing it. Use a dedicated test account with synthetic projects for database compatibility and rollback tests.

[Windows packaging](../scripts/ms_runtime.py) filters runtime DLLs and adjusts the imports of selected copied Python extensions and OCR libraries to use the installed Microsoft runtime. Review `notices/windows-imports.txt` for affected paths and hashes. If a dependency update changes the expected imports, inspect the new wheel and recheck its terms before updating the allowlist. Do not copy DLLs from the build host to work around a missing dependency.

**Linux and macOS.** Run `bash scripts/unix_packages.sh` on the matching OS. Linux uses `mksquashfs` from squashfs-tools and a checksum-verified AppImage runtime. A changed upstream digest stops packaging. Verify the upstream release independently before accepting a new digest. macOS uses `hdiutil` to create, verify and mount the image. Both paths run the packaged application with `--smoke`.

Use `CHECK_EXTERNAL_OCR=1 bash scripts/unix_packages.sh` with a local Tesseract installation and English language data to test OCR in the final package. On Linux, add `CHECK_X11=1` to the environment to run the extracted app with Qt's XCB plugin in a virtual display. This extra check requires `xvfb-run`, `xauth` and the [Qt platform libraries](https://doc.qt.io/qt-6/linux-requirements.html).

## Release review

The [Desktop workflow](../.github/workflows/build.yml) defines platform checks, dependency auditing and packaging. Review the jobs for the exact commit being released. A version tag can create a draft release after successful checks and builds. Verify the tag against [the application version](../src/doccheck/__init__.py) and check that the [release notes](release.md) link to the same tag.

1. Inspect the [inventory](../scripts/inventory.py) for each of `Windows`, `Linux` and `macOS`. `DocCheck-<platform>.cdx.json` records components and file hashes. The two Windows packages share one inventory. `Uninstall.exe` belongs to Setup and `portable.flag` belongs to the ZIP. Review `DocCheck-<platform>-notices.zip` for upstream credits, licenses and source instructions.
2. Keep `libiconv-1.18-source.zip` with the Windows downloads and `AppImage-runtime-source.zip` with the Linux download. Verify the matching Qt, PySide6 and Shiboken6 source links beside the binaries. Confirm access to corresponding sources for any additional libraries requiring them.
3. Before publication, verify every file against `SHA256SUMS.txt`, check the license texts against the tagged source and review installation, upgrade and signature limitations. After publication, download the files without credentials, compare their hashes to the draft and confirm the previous release and its notices remain accessible.

When changing a dependency, review its license, transitive dependencies and bundled native libraries. Keep the version pins, model digests, build scripts and [third-party notices](../THIRD_PARTY_NOTICES.md) consistent. Before submitting code, read the [contribution guide](../CONTRIBUTING.md) and [security reporting instructions](../SECURITY.md).
