# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Check the staged native files before packaging and after a test install."""

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from doccheck import BUILD_VERSION, LICENSE_NAME
from doccheck.licensing import OFFICIAL_SHA256


def check_pe(path):
    import pefile

    with pefile.PE(str(path), fast_load=True) as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        entries = {}
        for group in pe.FileInfo:
            for block in group:
                for table in getattr(block, "StringTable", []):
                    entries.update(table.entries)
        expected = {
            b"Comments": LICENSE_NAME.encode(),
            b"ProductVersion": BUILD_VERSION.encode(),
            b"LegalCopyright": b"Copyright (c) 2026 emirzhan",
        }
        if not expected.items() <= entries.items():
            raise ValueError(f"Missing or stale Windows version resources in {path.name}")


def check_frozen(executable):
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(executable))
    (name,) = [key for key in archive.toc if key.endswith(".pyz")]
    modules = archive.open_embedded_archive(name).toc
    if "PIL.Image" not in modules or {"PIL.ImageMath", "PIL._imagingmath", "readline"} & modules.keys():
        raise ValueError("Unexpected frozen module inventory")
    print(f"{len(modules)} frozen modules checked. No ImageMath or Readline.")


def check_bundle(folder):
    from PIL import features

    check_frozen(folder / ("DocCheck.exe" if sys.platform == "win32" else "DocCheck"))

    if features.check_feature("libimagequant"):
        raise ValueError("Recheck extra Pillow licensing before packaging libimagequant")
    base = folder / "_internal"
    notices = base / "notices"
    for name in ("LICENSE", "NOTICE", "LICENSE.ru.md", "LICENSE.kk.md", "COPYRIGHT.md", "THIRD_PARTY_NOTICES.md"):
        if (notices / name).read_bytes() != (ROOT / name).read_bytes():
            raise ValueError(f"Stale notice: {name}")
    if hashlib.sha256((notices / "LICENSE").read_bytes()).hexdigest() != OFFICIAL_SHA256:
        raise ValueError("Unexpected Apache license")
    for name in (
        "GPL-3.0.txt",
        "LGPL-3.0.txt",
        "LGPL-2.1.txt",
        "NotoSans/OFL.txt",
        "Qt-6.12.1-attributions.txt",
        "versions.txt",
    ):
        if not (notices / name).stat().st_size:
            raise ValueError(f"Empty notice: {name}")
    inventory = sorted(f.relative_to(base).as_posix() for f in base.rglob("*") if f.is_file())
    for item in inventory:
        name = Path(item).name.lower()
        if name.startswith(("_imagingmath.", "imagemath.")):
            raise ValueError(f"Unexpected ImageMath module: {item}")
        if name.startswith(("libreadline.", "readline.cpython-", "api-ms-win-")) or name == "ucrtbase.dll":
            raise ValueError(f"Unexpected bundled system component: {item}")
    if sys.platform == "win32":
        from ms_runtime import check_windows_payload

        check_pe(folder / "DocCheck.exe")
        check_windows_payload(folder)
    # Record the actual native payload for each OS in CI without exposing host paths.
    native = sorted(
        Path(p).name
        for p in inventory
        if ".so." in p
        or p.endswith((".dylib", ".dll", ".so"))
        or ".framework/Versions/" in p
        and Path(p).name.startswith("Qt")
    )
    print("Native libraries:", ", ".join(native))
    print(f"{len(inventory)} files checked in {folder.name}. License and library notices verified.")


if __name__ == "__main__":
    check_bundle(Path(sys.argv[1]))
