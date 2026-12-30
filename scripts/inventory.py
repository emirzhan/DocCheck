# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Compare delivered files to staging, export notices and a per-platform CycloneDX 1.6 BOM."""

import hashlib
import json
import platform
import plistlib
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from check_bundle import ROOT, check_bundle, check_frozen

from doccheck import BUILD_VERSION

RELEASE = ROOT / "release"
SYSTEM = {"win32": "Windows", "linux": "Linux", "darwin": "macOS"}[sys.platform]
REFERENCE = "Apache-2.0"
PRIVATE = re.compile(
    rb"-----BEGIN (?:RSA |OPENSSH |EC |ENCRYPTED )?PRIVATE KEY-----\s+[A-Za-z0-9+/]{40,}"
    rb"|gh[pousr]_[a-zA-Z0-9]{36}"
    rb"|github_pat_[a-zA-Z0-9_]{60,}|AKIA[A-Z0-9]{16}"
)
STALE = re.compile(rb"\bFUN" rb"RL\b|Free Use and Non-" rb"Resale License|Poly" rb"Form[- ]Internal[- ]Use", re.I)


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def contents(folder):
    results = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_symlink():
            if path.readlink().is_absolute() or not path.resolve(strict=True).is_relative_to(
                folder.resolve()
            ):
                raise ValueError(f"External symlink {rel}")
            results[rel] = "link:" + str(path.readlink())
        elif path.is_file():
            results[rel] = digest(path)
    return results


def validate_tree(staged, installed, extra=()):
    expected, actual = contents(staged), contents(installed)
    for name in extra:
        actual.pop(name, None)
    if actual != expected:
        diff = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
        raise ValueError(f"Package content differs from staging: {diff}")
    print(f"Matched {len(expected)} payload files and links to staging")


def audit(path):
    name = path.name.lower()
    if name.startswith(("libreadline.", "readline.cpython-", "api-ms-win-", "_imagingtk.", "test_")) or (
        name in {"ucrtbase.dll", ".env", ".ds_store", "direct_url.json", "record"}
        or path.suffix.lower()
        in {".key", ".pfx", ".pem", ".pdb", ".dmp", ".log", ".tmp", ".db", ".sqlite", ".dcbackup", ".bak"}
    ):
        raise ValueError(f"Unexpected package member {name}")
    data = path.read_bytes()
    if name.startswith(("_imagingmath.", "imagemath.")):
        raise ValueError(f"Unexpected ImageMath module in {name}")
    if PRIVATE.search(data) or STALE.search(data) or b"libreadline.so." in data:
        raise ValueError(f"Credential, stale license or Readline dependency in {name}")
    if any(str(ROOT).encode(enc) in data for enc in ("utf-8", "utf-16le")):
        raise ValueError(f"Build directory disclosed in {name}")


def libraries(notices, nsis):
    # versions.txt describes the source wheels and their separate licensing trees.
    for line in (notices / "versions.txt").read_text(encoding="utf-8").splitlines():
        if " | " not in line or line.startswith(("Windows OCR |", "VC++ ", "NSIS ")):
            continue
        label, terms, *rest = line.split(" | ")
        if label.startswith("OpenSSL "):
            label = " ".join(label.split()[:2])
            terms = "Apache-2.0"
        name, version = label.rsplit(" ", 1)
        record = {
            "type": "library",
            "name": name,
            "version": version,
            "licenses": [{"license": {"name": terms}}],
        }
        if rest and rest[0].startswith("https://pypi.org/"):
            record["purl"] = f"pkg:pypi/{name.lower()}@{version}"
        if name.lower() == "pillow" and version == "13.0.0":
            record["description"] = "CVE-2026-137940: ImageMath and _imagingmath excluded from this package."
        if name == "Noto Sans Regular and Bold":
            record["type"] = "data"
        if name in {"typing-extensions", "packaging", "setuptools"}:
            record.update(scope="optional", description="Build environment input with retained notices")
        if SYSTEM == "Linux" and name in {"OpenSSL", "SQLite"}:
            record.update(scope="excluded", description="External system library used on the test host")
        yield record
    if nsis:
        import tesserocr

        info = tesserocr.tesseract_version()
        for name, version, terms in [
            ("NSIS", nsis, "NSIS and zlib"),
            ("Tesseract", re.search(r"tesseract (\S+)", info)[1], "Apache-2.0"),
            ("Leptonica", re.search(r"leptonica-(\S+)", info)[1], "BSD-2-Clause"),
        ]:
            yield {
                "type": "library",
                "name": name,
                "version": version,
                "licenses": [{"license": {"name": terms}}],
            }


def member(name, sha):
    return {"type": "file", "name": name, "hashes": [{"alg": "SHA-256", "content": sha}]}


def create_inventory(folder, packages, nsis=None):
    if SYSTEM == "macOS":
        check_frozen(folder / "Contents/MacOS/DocCheck")
        info = plistlib.loads((folder / "Contents/Info.plist").read_bytes())
        if info["DocCheckBuild"] != BUILD_VERSION:
            raise ValueError("Unexpected macOS version")
        notices = folder / "Contents/Resources/notices"
    else:
        notices = folder / "_internal/notices"
    for path in (ROOT / "build/notices").rglob("*"):
        if path.is_file() and digest(path) != digest(notices / path.relative_to(ROOT / "build/notices")):
            raise ValueError(f"Wrong notice {path.name}")
    prefix = RELEASE / f"DocCheck-{SYSTEM}"
    with ZipFile(f"{prefix}-notices.zip", "w", compression=ZIP_DEFLATED) as archive:
        for path in sorted(notices.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(notices))
    components = list(libraries(notices, nsis))
    for name, sha in contents(folder).items():
        if name == "other.txt" and nsis:
            continue  # Sentinel introduced by the install/upgrade test.
        if sha.startswith("link:"):
            continue
        audit(folder / name)
        components.append(member(name, sha))
    if nsis:
        with ZipFile(packages[1]) as archive:
            flag = archive.read("DocCheck/portable.flag")
            if flag != b"DocCheck":
                raise ValueError("Invalid portable flag")
            components.append(member("portable.flag", hashlib.sha256(flag).hexdigest()))
    components.extend(member(path.name, digest(path)) for path in packages)
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "DocCheck",
                "version": BUILD_VERSION,
                "copyright": "Copyright © 2026 emirzhan",
                "licenses": [{"expression": REFERENCE}],
                "description": f"{SYSTEM} {platform.machine()}. Shared payload and package hashes. "
                "On Windows Uninstall.exe is installer-only, portable.flag ZIP-only. See notices for embedded "
                "components and optional build inputs. License reference applies to original DocCheck code only.",
            }
        },
        "components": components,
    }
    Path(f"{prefix}.cdx.json").write_text(
        json.dumps(bom, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    print(f"{SYSTEM} CycloneDX and offline notices: {len(components)} records")


if __name__ == "__main__":
    staged, unpacked, image = map(Path, sys.argv[1:])
    validate_tree(staged, unpacked)
    if SYSTEM == "Linux":
        check_bundle(unpacked)
    create_inventory(unpacked, [image])
