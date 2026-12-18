# Copyright 2026 emirzhan · FUNRL v1.0
"""Assemble local notices. The optional source bundle is built only for redistribution."""

import argparse
import hashlib
import io
import platform
import shutil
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
    "PySide6-Essentials", "shiboken6", "pillow", "pypdfium2", "openpyxl", "et-xmlfile",
    "xlrd", "defusedxml", "rapidfuzz", "regex", "pyzipper", "pycryptodomex",
    "pyinstaller", "pyinstaller-hooks-contrib",
)
OPTIONAL = ("packaging", "typing-extensions", "pypdf")
RECIPE = "4a9d928b0cc126a4dbc789013d49b046f9e68e70"
ICONV = (
    "https://ftp.gnu.org/pub/gnu/libiconv/libiconv-1.18.tar.gz",
    "3b08f5f4f9b4eb82f151a7040bfd6fe6c6fb922efe4b1659c66ea933276965e8",
)
FEEDSTOCK = (
    f"https://codeload.github.com/conda-forge/libiconv-feedstock/zip/{RECIPE}",
    "fb3e8e1353440ea4cd7b73fccad28d5bbdf749ce7eb923395920eb4c305914f9",
)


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
        if len(parts) < 2 or not parts[0].endswith(".dist-info"):
            continue
        if parts[1] == "licenses":
            # Make the OCR wheel's hidden subdirectory visible in Unix file browsers.
            names = ["wheel-licenses" if s == ".wheel-licenses" else s for s in parts[2:]]
        elif len(parts) == 2 and parts[1].lower().startswith(("licen", "copying", "authors", "notice")):
            names = parts[1:]
        else:
            continue
        copy_notice(Path(entry.locate()), Path(name, *names))
        count += 1
    if count == 0:
        raise ValueError(f"Missing license in {name} {package.version}")
    return f"{name} {package.version} | https://pypi.org/project/{name}/{package.version}/"


def assemble():
    records = [f"CPython {platform.python_version()} | https://www.python.org/"]
    for name in ("LICENSE", "LICENSE.ru.md", "LICENSE.kk.md", "COPYRIGHT.md", "THIRD_PARTY_NOTICES.md"):
        copy_notice(ROOT / name, Path(name))
    for name in ("GPL-3.0.txt", "LGPL-3.0.txt", "Apache-2.0.txt", "NSIS-3.04.txt",
                 "Qt-6.12.1-attributions.txt"):
        copy_notice(ASSETS / name, Path(name))
    python_dirs = [Path(sys.base_prefix), Path(sysconfig.get_path("stdlib"))]
    license_path = next((d / "LICENSE.txt" for d in python_dirs if (d / "LICENSE.txt").is_file()),
                        ASSETS / "CPython-3.13.txt")
    copy_notice(license_path, Path("CPython", "LICENSE.txt"))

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
        copy_notice(OUTPUT / "tesserocr/wheel-licenses/libiconv/COPYING.LIB", Path("LGPL-2.1.txt"))
    for name in ("PySide6-Essentials", "shiboken6"):
        if distribution(name).version != "6.12.1":
            raise ValueError(f"Update corresponding Qt source URLs and attributions for {name}.")
    records.extend([
        "Qt 6.12.1 | LGPLv3 | See THIRD_PARTY_NOTICES.md for sources and replacement instructions.",
        "tessdata_fast 4.1.0 | eng, kaz, rus, osd | https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0",
    ])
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
    path = BUILD / "libiconv-1.18-source.zip"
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
    args = parser.parse_args()
    assemble()
    if args.libiconv_source:
        source_archive()
