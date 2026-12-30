# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Stage Windows binaries without redistributing Microsoft's runtime."""

import hashlib
import re
import sys
from pathlib import Path

import pefile

RUNTIME = re.compile(
    r"(?:api-ms-win-|ext-ms-win-|ucrtbase|msvcp|msvcr|vcruntime|vcomp|vccorlib|vcamp|"
    r"concrt|mfc\d|vc_redist|vcredist|d3dcompiler_|dxcompiler|dxil\.)",
    re.I,
)
# Schannel is Qt's native TLS provider on Windows. Do not pick up optional OpenSSL
# libraries from unrelated applications on PATH. Python and OCR have their own copies.
SKIP = {"libcrypto-3-x64.dll", "libssl-3-x64.dll", "qopensslbackend.dll"}
RAPID = b"msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll"
OCR = b"msvcp140-7c26614e1d733892c2deac7e245ce115.dll"
TARGETS = {
    **{
        f"rapidfuzz/{stem}.cp313-win_amd64.pyd": RAPID
        for stem in (
            "distance/_initialize_cpp",
            "distance/metrics_cpp",
            "distance/metrics_cpp_x86_64_v3",
            "fuzz_cpp",
            "fuzz_cpp_x86_64_v3",
            "process_cpp_impl",
            "utils_cpp",
        )
    },
    "tesserocr/tesserocr.cp313-win_amd64.pyd": OCR,
    "tesserocr.libs/Lerc-6327da11690eb9d3a15269759221b0b7.dll": OCR,
    "tesserocr.libs/tesseract55-a353c6df28c139558755a8cce82db953.dll": OCR,
}
CANONICAL = b"msvcp140.dll"
CHANGE = b"Modified by DocCheck: import the system MSVCP140.dll instead of the wheel's private copy."


def redirect_import(source, destination, expected):
    """Edit only the name in an audited unsigned third-party file, never in the installed wheel."""
    data = bytearray(source.read_bytes())
    with pefile.PE(data=bytes(data), fast_load=True) as pe:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        imported = [d for d in pe.DIRECTORY_ENTRY_IMPORT if d.dll == expected]
        if len(imported) != 1 or pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size:
            raise ValueError(f"Unreviewed import or signed binary: {source.name}")
        offset = pe.get_offset_from_rva(imported[0].struct.Name)
        if data[offset : offset + len(expected) + 1] != expected + b"\0":
            raise ValueError(f"Invalid PE import: {source.name}")
        data[offset : offset + len(expected)] = CANONICAL.ljust(len(expected), b"\0")
    # Retain an individual modification notice in the file as well as in the notice directory.
    data.extend(b"\n" + CHANGE + b"\n")
    with pefile.PE(data=bytes(data), fast_load=True) as pe:
        pe.OPTIONAL_HEADER.CheckSum = pe.generate_checksum()
        destination.parent.mkdir(parents=True, exist_ok=True)
        pe.write(str(destination))


def prepare_windows(binaries, staging):
    result, changes = [], {}
    roots = (Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve())
    for dest, src, kind in binaries:
        relative = Path(dest).as_posix()
        name = Path(dest).name.lower()
        if RUNTIME.match(name) or name in SKIP:
            continue
        source = Path(src).resolve()
        if not any(source.is_relative_to(root) for root in roots):
            raise ValueError(f"Unexpected native dependency from outside Python or its wheels: {dest}")
        if relative in TARGETS:
            staged = staging / relative
            redirect_import(source, staged, TARGETS[relative])
            changes[relative] = hashlib.sha256(staged.read_bytes()).hexdigest()
            src = str(staged)
        result.append((dest, src, kind))
    if changes.keys() != TARGETS.keys():
        raise ValueError(f"Re-audit Windows import set: {TARGETS.keys() - changes.keys()}")
    notice = staging / "windows-imports.txt"
    notice.write_text(
        CHANGE.decode() + "\n"
        "RapidFuzz and tesserocr: MIT. Lerc and Tesseract: Apache-2.0.\n"
        "See the accompanying wheel licenses. Original authors retain their rights.\n"
        "Prerequisite: latest Microsoft Visual C++ v14 Redistributable x64, installed separately.\n"
        "https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist\n\n"
        "Modified files (SHA-256 and path relative to _internal):\n"
        + "".join(f"{changes[p]}  {p}\n" for p in sorted(changes)),
        encoding="utf-8",
        newline="\n",
    )
    return result, notice


def check_windows_payload(folder):
    """Check the final binaries, including the files extracted by Setup."""
    base = folder / "_internal"
    notice = (base / "notices/windows-imports.txt").read_text(encoding="utf-8")
    checked = 0
    changed = set()
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        name = path.name.lower()
        if RUNTIME.match(name) or name in SKIP:
            raise ValueError(f"Unexpected bundled runtime: {path.name}")
        with path.open("rb") as stream:
            if stream.read(2) != b"MZ":
                continue
        checked += 1
        with pefile.PE(str(path), fast_load=True) as pe:
            # Imports, resources and delay imports, including PE files with arbitrary names.
            pe.parse_data_directories(directories=[1, 2, 13])
            for group in getattr(pe, "FileInfo", []):
                for block in group:
                    for table in getattr(block, "StringTable", []):
                        if b"microsoft" in table.entries.get(b"CompanyName", b"").lower():
                            raise ValueError(f"Unexpected Microsoft binary: {path.name}")
            imports = {
                entry.dll.lower()
                for attr in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT")
                for entry in getattr(pe, attr, [])
            }
            if any(re.match(rb"(?:msvcp|vcruntime|vcomp)\d.*-", dll) for dll in imports):
                raise ValueError(f"Private runtime import in {path.name}")
            rel = path.relative_to(base).as_posix() if path.is_relative_to(base) else None
            if rel in TARGETS:
                raw = path.read_bytes()
                if CANONICAL not in imports or CHANGE not in raw or not pe.verify_checksum():
                    raise ValueError(f"Missing system import, notice or invalid checksum: {rel}")
                if f"{hashlib.sha256(raw).hexdigest()}  {rel}\n" not in notice:
                    raise ValueError(f"Notice mismatch: {rel}")
                changed.add(rel)
    if changed != TARGETS.keys():
        raise ValueError(f"Missing Windows dependencies: {TARGETS.keys() - changed}")
    print(f"Windows: {checked} PE files, no bundled Microsoft DLLs, {len(changed)} system redirects.")
