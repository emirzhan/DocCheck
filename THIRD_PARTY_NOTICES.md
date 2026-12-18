# Third-party software and source access

DocCheck's [FUNRL](LICENSE) applies to the project's own material. All third-party works retain their own terms and credits. The notices directory in a desktop distribution contains license texts and `versions.txt`, an inventory of the build inputs. In a standard Windows installation look in `_internal/notices` beside the application. Some wheels supply notices for optional platforms or components. Inclusion of a notice alone does not mean that component is loaded.

## Qt, PySide6 and Shiboken6

This product uses **Qt 6.12.1, PySide6 Essentials 6.12.1 and Shiboken6 6.12.1** from The Qt Company and contributors under the GNU Lesser General Public License, version 3. The libraries and their use are covered by [LGPLv3](https://spdx.org/licenses/LGPL-3.0-only.html), which incorporates [GPLv3](https://spdx.org/licenses/GPL-3.0-only.html). Both texts are included as `LGPL-3.0.txt` and `GPL-3.0.txt`. Commercial-license information in an upstream wheel describes an alternative. This project uses the LGPL option.

**Corresponding source, at no charge.** The distributed libraries come from upstream wheels. DocCheck makes no changes to their source.

| Libraries | Complete upstream source downloads |
| --- | --- |
| Qt, including Qt Base and Qt SVG | [Qt 6.12.1 source archive](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz) · [alternate formats](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/) |
| PySide6 and Shiboken6 | [Qt for Python 6.12.1 source archive](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz) · [alternate formats](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/) |

**Replacing libraries.** You may modify the LGPL portions, replace them, relink, install and run the result, and reverse engineer the combined work to debug those changes. Close DocCheck and back up the installation. Use a build for the same CPU, operating system, Python ABI and library interfaces. In the unpacked application locate the `PySide6` and `shiboken6` directories, including any Qt libraries and plugins under them or in their parent directory. Replace the corresponding shared libraries or Python extension modules in place, preserving import names and relative paths. Replace dependent plugins together when needed. Relaunch and check startup and PDF output. You can also run the project from source against a modified build in your Python environment. See the [Qt for Python build guide](https://doc.qt.io/qtforpython-6/building_from_source/index.html).

Qt module notices are collected in `Qt-6.12.1-attributions.txt`. They include the component notices from Qt Base's `src` attribution records for the desktop libraries, SVG, [Qt Image Formats](https://doc.qt.io/qt-6/qtimageformats-index.html), supporting platforms and [Mesa llvmpipe](https://doc.qt.io/qt-6.12/qt-attribution-llvmpipe.html). Where applicable the FreeType License, CC0 for BLAKE2 and the Academic Free License for D-Bus headers are selected. Source for the Public Suffix List data under MPL 2.0 is available in the linked Qt source tree under `qtbase/src/3rdparty/libpsl` and at the [upstream revision](https://github.com/publicsuffix/list/tree/e452c7058d6946bd76952b128c12f5ce87a5acb8).

## Runtime and document processing

PDF reports embed portions of [Noto Sans Regular and Bold](https://github.com/notofonts/noto-fonts/tree/main/hinted/ttf/NotoSans), © 2018 The Noto Project Authors, under the [SIL Open Font License 1.1](assets/fonts/OFL.txt). The original font files and license travel together in the application resources.

| Component | License and attribution |
| --- | --- |
| [CPython](https://www.python.org/psf/license/) | Python Software Foundation License v2 and historical terms, including the CPython distribution's component notices. The interpreter is packaged with the application. |
| [SQLite](https://www.sqlite.org/copyright.html), [OpenSSL 3](https://openssl-library.org/source/license/) | SQLite is in the public domain. OpenSSL 3 uses Apache 2.0. |
| [openpyxl](https://pypi.org/project/openpyxl/), [et-xmlfile](https://pypi.org/project/et-xmlfile/), [xlrd](https://pypi.org/project/xlrd/) | MIT, MIT with Python-derived material, and the BSD-style license supplied by xlrd respectively. |
| [defusedxml](https://pypi.org/project/defusedxml/), [regex](https://pypi.org/project/regex/), [RapidFuzz](https://pypi.org/project/RapidFuzz/) | PSF 2.0, Apache 2.0 with CNRI Python terms, and MIT respectively. |
| [Pillow](https://pypi.org/project/pillow/) | MIT-CMU with the wheel's separate image, font and compression library notices. |
| [pypdfium2](https://pypi.org/project/pypdfium2/) and [PDFium](https://pdfium.googlesource.com/pdfium/) | Apache 2.0 / BSD-3-Clause for the binding, BSD-style terms for PDFium and separate upstream terms for its dependencies. Keep the wheel's `LICENSES` and `BUILD_LICENSES` trees. |
| [pyzipper](https://pypi.org/project/pyzipper/), [PyCryptodomex](https://pypi.org/project/pycryptodomex/) | MIT with Python-derived material, and public-domain / BSD-2-Clause material respectively. |
| Additional build inputs when present | [packaging](https://pypi.org/project/packaging/) under Apache 2.0 or BSD-2-Clause, [typing-extensions](https://pypi.org/project/typing-extensions/) under PSF 2.0 and [pypdf](https://pypi.org/project/pypdf/) under BSD-3-Clause. |

This software is based in part on the work of the Independent JPEG Group. Portions of this software are copyright © 1996–2026 The FreeType Project (https://freetype.org). All rights reserved.

## Local OCR

The Windows OCR wheel combines [tesserocr](https://pypi.org/project/tesserocr/2.13.0/) (MIT), [Tesseract](https://github.com/tesseract-ocr/tesseract) (Apache 2.0), [Leptonica](https://github.com/DanBloomberg/leptonica) (BSD-style terms) and upstream native dependencies. Their supplied terms and credits are in `tesserocr/wheel-licenses`, including the runtime components for Windows. The four [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0) resources for English, Kazakh, Russian and script/orientation detection use [Apache 2.0](https://github.com/tesseract-ocr/tessdata_fast/blob/4.1.0/LICENSE). See `Apache-2.0.txt`. On systems using a separately installed Tesseract, its distributor provides the applicable engine licenses.

Windows OCR uses **GNU libiconv and libcharset 1.18**, dynamically linked under LGPL 2.1. See `LGPL-2.1.txt`. The release companion `libiconv-1.18-source.zip` contains [GNU sources](https://ftp.gnu.org/pub/gnu/libiconv/libiconv-1.18.tar.gz) and [Windows build instructions and patches](https://github.com/conda-forge/libiconv-feedstock/tree/4a9d928b0cc126a4dbc789013d49b046f9e68e70/recipe). Locate the `iconv-*.dll` and `charset-*.dll` libraries in the application, normally under `tesserocr.libs`. Compatible replacements are permitted as described above. Preserve the hashed import names used by the wheel, or rebuild the binding against the changed dependencies. No DocCheck activation or vendor signature is required.

## Packaging and redistribution

- [PyInstaller](https://pyinstaller.org/en/stable/license.html) uses GPLv2 or later with an exception for its bootloader and related files in packaged applications. The community hooks package specifies Apache 2.0 for its runtime hooks. Both upstream notices are included.
- [Setuptools](https://github.com/pypa/setuptools/blob/main/LICENSE) is MIT licensed. Its bundled dependencies retain their terms under `setuptools/_vendor` in the notices directory.
- The Windows installer uses [NSIS](https://nsis.sourceforge.io/License) with zlib compression. See `NSIS-3.04.txt` from [the 3.04 release](https://github.com/kichik/nsis/blob/v304/COPYING). The NSIS tool itself is a build dependency.
- Linux AppImages use the separately executable [type-2 runtime](https://github.com/AppImage/type2-runtime/tree/fedfad51acc2860b2916a1eef32ba4a500ff31ef) under MIT with musl, libfuse (LGPL 2.1), squashfuse, mimalloc, zstd and zlib. See `AppImage.txt`. The release companion `AppImage-runtime-source.zip` contains the launcher, build instructions, libfuse patch, libfuse and squashfuse source. You may rebuild or relink this launcher independently. To run DocCheck with replacement libraries outside the read-only image, run `./DocCheck-Linux.AppImage --appimage-extract`, replace the compatible shared libraries under `squashfs-root/_internal` and run `squashfs-root/AppRun`. For redistribution, `python scripts/notices.py --appimage-source` prepares the companion source archive.
- For source builds, run `python scripts/notices.py` in the packaging environment to populate `build/notices`. Include this directory with the application. For Windows releases use `python scripts/notices.py --libiconv-source` and publish the separate source ZIP alongside the Windows files.
- Redistributors must preserve the notices, library replacement rights and corresponding source access. Put the source links next to the binary download and keep equivalent access available. Recheck the module list and licensing for every changed build. If an upstream source link stops working, supply an equivalent mirror. Please [report unavailable sources](https://github.com/emirzhan/DocCheck/issues/new?title=Source%20access) with the affected release and library.
