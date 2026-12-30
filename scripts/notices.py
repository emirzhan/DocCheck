# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Assemble local notices. The optional source bundle is built only for redistribution."""

import argparse
import hashlib
import io
import json
import platform
import shutil
import sqlite3
import ssl
import sys
import sysconfig
import urllib.request
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
OUTPUT = BUILD / "notices"
ASSETS = ROOT / "assets" / "licenses"
RUNTIME = (
    "PySide6-Essentials",
    "shiboken6",
    "pillow",
    "pypdfium2",
    "openpyxl",
    "et-xmlfile",
    "xlrd",
    "defusedxml",
    "rapidfuzz",
    "regex",
    "pyzipper",
    "pycryptodomex",
    "pyinstaller",
    "pyinstaller-hooks-contrib",
)
OPTIONAL = ("packaging", "typing-extensions", "setuptools")
TERMS = {
    "PySide6-Essentials": "LGPL-3.0-only",
    "shiboken6": "LGPL-3.0-only",
    "pillow": "MIT-CMU and wheel component notices",
    "pypdfium2": "Apache-2.0 / BSD-3-Clause and PDFium BUILD_LICENSES",
    "openpyxl": "MIT",
    "et-xmlfile": "MIT and Python-derived code",
    "xlrd": "BSD-style (see xlrd/LICENSE)",
    "defusedxml": "PSF-2.0",
    "rapidfuzz": "MIT",
    "regex": "Apache-2.0 AND CNRI-Python",
    "pyzipper": "MIT and Python-derived code",
    "pycryptodomex": "BSD-2-Clause and public domain",
    "pyinstaller": "GPL-2.0-or-later with bootloader exception",
    "pyinstaller-hooks-contrib": "GPL-2.0-or-later, Apache-2.0 for runtime hooks",
    "packaging": "Apache-2.0 OR BSD-2-Clause",
    "typing-extensions": "PSF-2.0",
    "setuptools": "MIT and vendor notices",
    "tesserocr": "MIT and wheel component notices",
}
RECIPE = "4a9d928b0cc126a4dbc789013d49b046f9e68e70"
ICONV = (
    "https://ftp.gnu.org/pub/gnu/libiconv/libiconv-1.18.tar.gz",
    "3b08f5f4f9b4eb82f151a7040bfd6fe6c6fb922efe4b1659c66ea933276965e8",
)
FEEDSTOCK = (
    f"https://codeload.github.com/conda-forge/libiconv-feedstock/zip/{RECIPE}",
    "fb3e8e1353440ea4cd7b73fccad28d5bbdf749ce7eb923395920eb4c305914f9",
)
APPIMAGE_SOURCES = {
    "type2-runtime.zip": (
        "https://codeload.github.com/AppImage/type2-runtime/zip/fedfad51acc2860b2916a1eef32ba4a500ff31ef",
        "7959245a48be03e7b1fe9eeae5ef18ec0df4aef59cfac283df5d888c2b479a13",
    ),
    "fuse-3.15.0.tar.xz": (
        "https://github.com/libfuse/libfuse/releases/download/fuse-3.15.0/fuse-3.15.0.tar.xz",
        "70589cfd5e1cff7ccd6ac91c86c01be340b227285c5e200baa284e401eea2ca0",
    ),
    "squashfuse-0.5.2.tar.gz": (
        "https://github.com/vasi/squashfuse/archive/0.5.2.tar.gz",
        "db0238c5981dabbd80ee09ae15387f390091668ca060a7bc38047912491443d3",
    ),
}


def copy_notice(source: Path, relative: Path):
    if relative.is_absolute() or ".." in relative.parts or relative.drive:
        raise ValueError(f"Unsafe license path {relative}")
    target = OUTPUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if not source.is_file() or not source.stat().st_size:
        raise ValueError(f"Missing or empty notice {source}")
    shutil.copyfile(source, target)


def wheel_notices(name: str) -> str:
    package = distribution(name)
    count = 0
    for entry in package.files or ():
        parts = entry.parts
        if name == "setuptools" and parts[:2] == ("setuptools", "_vendor"):
            if entry.name.lower().startswith(("license", "licence", "copying")):
                copy_notice(Path(entry.locate()), Path(*parts))
            continue
        if len(parts) < 2 or not parts[0].endswith(".dist-info"):
            continue
        if parts[1] == "licenses":
            # These packages were build inputs to the wheel, not part of our OCR payload.
            if name == "tesserocr" and parts[2:3] == (".wheel-licenses",) and parts[3] in {
                "ucrt", "vc", "vc14_runtime", "vcomp14",
            }:
                continue
            # Make the OCR wheel's hidden subdirectory visible in Unix file browsers.
            names = ["wheel-licenses" if s == ".wheel-licenses" else s for s in parts[2:]]
        elif len(parts) == 2 and parts[1].lower().startswith(("licen", "copying", "authors", "notice")):
            names = parts[1:]
        else:
            continue
        copy_notice(Path(entry.locate()), Path(name, *names))
        count += 1
    if name in {"PySide6-Essentials", "shiboken6"}:
        # Some wheels provide only the alternate commercial terms.
        # Include the chosen license under each component on every platform.
        for notice in ("LGPL-3.0.txt", "GPL-3.0.txt", "Qt-6.12.1-attributions.txt"):
            copy_notice(ASSETS / notice, Path(name, notice))
            count += 1
    if count == 0:
        raise ValueError(f"Missing license in {name} {package.version}")
    return f"{name} {package.version} | {TERMS[name]} | https://pypi.org/project/{name}/{package.version}/"


def assemble():
    # A build on top of a different environment must never reuse its notice tree.
    if OUTPUT.exists():
        if OUTPUT.resolve() != ROOT / "build" / "notices" or OUTPUT.is_symlink():
            raise ValueError("Unsafe generated notices path")
        shutil.rmtree(OUTPUT)
    records = [
        f"CPython {platform.python_version()} | PSF-2.0 and historical terms | https://www.python.org/",
        f"SQLite {sqlite3.sqlite_version} | public domain | https://www.sqlite.org/copyright.html",
        f"{ssl.OPENSSL_VERSION} | see CPython and OpenSSL notices for this build",
        "Noto Sans Regular and Bold 2.008 | OFL-1.1 | NotoSans/OFL.txt",
        "Qt 6.12.1 | LGPL-3.0-only | See THIRD_PARTY_NOTICES.md for sources and replacement instructions.",
    ]
    copy_notice(ROOT / "assets/fonts/OFL.txt", Path("NotoSans/OFL.txt"))
    for name in ("LICENSE", "NOTICE", "LICENSE.ru.md", "LICENSE.kk.md", "COPYRIGHT.md", "THIRD_PARTY_NOTICES.md"):
        copy_notice(ROOT / name, Path(name))
    for name in (
        "GPL-3.0.txt",
        "LGPL-2.1.txt",
        "LGPL-3.0.txt",
        "Qt-6.12.1-attributions.txt",
    ):
        copy_notice(ASSETS / name, Path(name))
    python_dirs = [Path(sys.base_prefix), Path(sysconfig.get_path("stdlib"))]
    license_path = next(
        (d / "LICENSE.txt" for d in python_dirs if (d / "LICENSE.txt").is_file()),
        ASSETS / "CPython-3.13.txt",
    )
    copy_notice(license_path, Path("CPython", "LICENSE.txt"))
    copy_notice(ASSETS / "CPython-additional.rst", Path("CPython", "additional.rst"))
    pdfium = json.loads(
        distribution("pypdfium2").locate_file("pypdfium2_raw/version.json").read_text(encoding="utf-8")
    )
    version = ".".join(str(pdfium[key]) for key in ("major", "minor", "build", "patch"))
    records.append(f"PDFium {version} | BSD-style and dependency terms | pypdfium2/BUILD_LICENSES")

    for name in RUNTIME:
        records.append(wheel_notices(name))
    for name in OPTIONAL:
        try:
            records.append(wheel_notices(name))
        except PackageNotFoundError:
            continue
    if sys.platform == "win32":
        records.append(wheel_notices("tesserocr"))
        if distribution("tesserocr").version != "2.13.0":
            raise ValueError("Recheck the OCR wheel and its libiconv source before changing versions.")
        for name in ("NSIS-3.04.txt", "NSIS-3.10.txt"):
            copy_notice(ASSETS / name, Path(name))
        import tesserocr

        records.extend(
            [
                f"Windows OCR | {tesserocr.tesseract_version().strip()}",
                "GNU libiconv and libcharset 1.18 | LGPL-2.1 | libiconv-1.18-source.zip",
                "tessdata_fast 4.1.0 | Apache-2.0 | eng, kaz, rus, osd",
                "NSIS installer | zlib compression | see NSIS-3.10.txt (CI) or NSIS-3.04.txt (local build)",
                "VC++ v14 x64 | system prerequisite, no Microsoft runtime binaries bundled",
            ]
        )
    if sys.platform.startswith("linux"):
        copy_notice(ASSETS / "AppImage.txt", Path("AppImage.txt"))
        copy_notice(ASSETS / "ICU-73.txt", Path("ICU-73.txt"))
        records.extend(
            [
                "ICU 73 | Unicode notices | ICU-73.txt",
                "AppImage type-2 runtime fedfad51 | MIT and dependency terms | AppImage.txt",
                "libfuse 3.15.0 | LGPL-2.1 | AppImage-runtime-source.zip",
                "squashfuse 0.5.2 | BSD-style | AppImage.txt",
            ]
        )
    if sys.platform == "darwin":
        copy_notice(ASSETS / "ncurses.txt", Path("ncurses.txt"))
    for name in ("PySide6-Essentials", "shiboken6"):
        if distribution(name).version != "6.12.1":
            raise ValueError(f"Update corresponding Qt source URLs and attributions for {name}.")
    (OUTPUT / "versions.txt").write_text("\n".join(records) + "\n", encoding="utf-8")
    print(f"{len(records)} component records in {OUTPUT}")


def source_file(url: str, digest: str) -> bytes:
    cache = BUILD / "source-cache" / digest
    if cache.is_file():
        data = cache.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read(10 * 1024**2)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected source digest for {url}")
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return data


def source_archive():
    """Supply LGPL 2.1 library sources alongside the Windows binary download."""
    files = {"libiconv-1.18.tar.gz": source_file(*ICONV)}
    with ZipFile(io.BytesIO(source_file(*FEEDSTOCK))) as feedstock:
        prefix = f"libiconv-feedstock-{RECIPE}/"
        for file in feedstock.infolist():
            if not file.is_dir() and file.filename.startswith((prefix + "recipe/", prefix + "LICENSE.txt")):
                files["conda-forge/" + file.filename.removeprefix(prefix)] = feedstock.read(file)
    if b"1.18" not in files["conda-forge/recipe/meta.yaml"] or "conda-forge/LICENSE.txt" not in files:
        raise ValueError("Expected conda-forge build recipe and license")
    files["README.txt"] = (
        "GNU libiconv 1.18 and libcharset | LGPL 2.1 | Windows OCR dependencies\n"
        "DocCheck uses the dynamic libraries from tesserocr 2.13.0, unchanged by DocCheck.\n"
        f"GNU release source: {ICONV[0]}\nSHA-256: {ICONV[1]}\n"
        f"Windows build recipe: https://github.com/conda-forge/libiconv-feedstock/tree/{RECIPE}\n"
        "See COPYING.LIB, README and INSTALL inside the GNU archive for library terms and build help.\n"
        "The conda-forge recipe includes the Windows CMake patches and build/install commands.\n"
        "The wheel uses renamed DLLs. When replacing an individual library, preserve its filename\n"
        "and the dependency names used by its importer. Back up the installation first.\n"
    ).encode("utf-8")
    write_bundle(BUILD / "libiconv-1.18-source.zip", files)


def appimage_archive():
    """Include the source and relinking scripts for the independent Linux launcher."""
    files = {name: source_file(*data) for name, data in APPIMAGE_SOURCES.items()}
    files["README.txt"] = (
        "AppImage type 2 runtime source, libfuse 3.15.0 and squashfuse 0.5.2\n"
        "Extract type2-runtime.zip and see BUILD.md and scripts/common/install-dependencies.sh.\n"
        "The latter specifies the libfuse patch in patches/libfuse/mount.c.diff and the build flags.\n"
        "Use your own compatible libfuse build to relink the runtime with src/runtime/Makefile.\n"
        "The application can also be run separately using --appimage-extract and squashfs-root/AppRun.\n\n"
        + "".join(f"{sha}  {name}\n{url}\n" for name, (url, sha) in APPIMAGE_SOURCES.items())
    ).encode()
    write_bundle(ROOT / "release/AppImage-runtime-source.zip", files)


def write_bundle(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(ZipInfo(name), data)
    with ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Source bundle failed CRC check")
    print(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--libiconv-source", action="store_true", help="Fetch verified sources for Windows")
    parser.add_argument(
        "--appimage-source", action="store_true", help="Fetch verified Linux launcher sources"
    )
    args = parser.parse_args()
    assemble()
    if args.libiconv_source:
        source_archive()
    if args.appimage_source:
        appimage_archive()
