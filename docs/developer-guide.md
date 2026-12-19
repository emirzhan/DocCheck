# Developer guide

DocCheck is a native Python 3.13 desktop application. Its normal workflow runs in a single process with a local SQLite database. No web server, API key or account is needed. Start with the [architecture](architecture.md), [data model](database.md) and [contribution process](../CONTRIBUTING.md).

## Set up a checkout

Use 64-bit CPython 3.13 on the target platform. From the repository root, create an isolated environment. Install the pinned [development dependencies](../requirements-dev.txt), which include the [runtime set](../requirements.txt). The following commands use PowerShell on Windows and do not require activating the virtual environment.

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

Keep test materials fictional. Never attach a user database, scanned documents or a complete local profile to an issue. Check the [test record](testing.md) for what has actually been verified.

## Package on the target OS

The [PolyForm Internal Use License 1.0.0](../LICENSE) permits making changes and building for internal business use. These instructions do not grant permission to share a build. Publishing instructions are for the rightsholder and parties with separate authority.

Use a clean checkout or a disposable build directory. PyInstaller's `--noconfirm` build replaces previous output under `dist/DocCheck`. Keep real portable data outside that tree. Generate the Windows OCR models before packaging.

```sh
python scripts/build.py
```

The [bundle specification](../scripts/DocCheck.spec) collects translations, templates, icons, license notices and replaceable libraries. [scripts/notices.py](../scripts/notices.py) reads installed wheel metadata. Windows builds also fetch and verify the libiconv source and recipe. [Bundle checks](../scripts/check_bundle.py) verify the license, notices, excluded libraries and Windows resources. Linux builds use OS libraries where available. The AppImage needs compatible native dependencies on the target system.

**Windows x64.** Install NSIS with Modern UI 2. Run `python scripts/windows.py`. If the NSIS compiler is outside its default location, pass the full path to `makensis.exe` as the first argument. The script creates the portable ZIP and the installer, then installs into a temporary target twice, checks startup and runs the uninstaller. The `/TEST` option skips Start menu and registry integration during this exercise. Check normal shortcuts and uninstall registration separately on a test account.

**Linux and macOS.** Run `bash scripts/unix_packages.sh` on the matching OS. Linux uses `mksquashfs` from squashfs-tools and a checksum-verified AppImage runtime. A changed upstream digest stops packaging. Verify the upstream release independently before accepting a new digest. macOS uses `hdiutil` to create, verify and mount the image. Both paths run the packaged application with `--smoke`.

## Release review

The [Desktop workflow](../.github/workflows/build.yml) defines platform checks, dependency auditing and packaging. Review the jobs for the exact commit being released. A version tag can create a draft prerelease after successful checks and builds. Verify the artifact names, digests, notices, source archive, signature status and installation steps before making a release public.

When changing a dependency, review its license, transitive dependencies and bundled native libraries. Keep the version pins, model digests, build scripts and [third-party notices](../THIRD_PARTY_NOTICES.md) consistent. Before submitting code, read the [CLA](../CLA.md) and [security reporting instructions](../SECURITY.md).
