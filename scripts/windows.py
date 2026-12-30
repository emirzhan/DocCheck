# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Package and exercise both Windows distributions in isolated paths."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root / "src"))
from check_bundle import check_bundle, check_pe
from inventory import create_inventory, validate_tree

from doccheck import BUILD_VERSION, LICENSE_NAME

release = root / "release"
release.mkdir(exist_ok=True)
bundle = root / "dist" / "DocCheck"
exe = bundle / "DocCheck.exe"
env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PATH=os.environ["SystemRoot"] + r"\System32")
previous_installers = {
    "4f528b0c85bd2150189a9dfce61e254075f162fdffdfb1abd0244a11d588b0b8",
    "05d40f4504386ddf61c8b42cd8e73012a3fc02a09374bbeebf5cb093b3848a0b",
}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("compiler", type=Path, nargs="?")
parser.add_argument("--upgrade-from", type=Path, help="Previous official installer for the upgrade test")
args = parser.parse_args()


def smoke(path):
    subprocess.run(
        [path, "--smoke"], env=env, timeout=120, check=True, creationflags=subprocess.CREATE_NO_WINDOW
    )
    print("Passed application check", path, flush=True)


check_bundle(bundle)
smoke(exe)
archive = release / "DocCheck-Portable-Windows-x64.zip"
installer = release / "DocCheck-Setup-Windows-x64.exe"
files = []
folders = []
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for path in sorted(bundle.rglob("*")):
        rel = path.relative_to(bundle)
        if path.is_dir():
            folders.append(rel)
        else:
            files.append(rel)
            z.write(path, Path("DocCheck") / rel)
    z.writestr("DocCheck/portable.flag", "DocCheck")
with (root / "build" / "files.nsh").open("w", encoding="utf-8-sig") as output:
    for file in files:
        print(f'Delete "$INSTDIR\\{file}"', file=output)
    for folder in reversed(folders):
        print(f'RMDir "$INSTDIR\\{folder}"', file=output)
with (root / "build/obsolete.nsh").open("w", encoding="utf-8-sig") as output:
    # Only retired package files recorded in older portable archives. No globs or recursive removal.
    for line in (root / "scripts/windows-obsolete.txt").read_text(encoding="utf8").splitlines():
        path = Path(line)
        if path.parts[0] != "_internal" or ".." in path.parts or set(line) & set('*?:$"'):
            raise ValueError(f"Unsafe cleanup path {line}")
        if path not in files:
            print(f'Delete "$INSTDIR\\{path}"', file=output)
compiler = args.compiler or Path(os.environ["ProgramFiles(x86)"]) / "NSIS" / "makensis.exe"
nsis = subprocess.check_output([compiler, "/VERSION"], text=True).strip()
print("NSIS", nsis, flush=True)
# NSIS reads the UTF-16 BOM and displays Windows line breaks. The installed LICENSE
# itself is the unmodified upstream file.
(root / "build/installer-license.txt").write_text(
    (root / "LICENSE").read_text(encoding="utf8"), encoding="utf-16", newline="\r\n"
)
number, _, candidate = BUILD_VERSION.partition("-rc.")
subprocess.run(
    [
        compiler,
        "/V2",
        "/INPUTCHARSET",
        "UTF8",
        f"/DNUMERIC_VERSION={number}.{int(candidate or 0)}",
        f"/DBUILD_VERSION={BUILD_VERSION}",
        f"/DLICENSE_NAME={LICENSE_NAME}",
        "scripts/setup.nsi",
    ],
    check=True,
)
check_pe(installer)
shutil.copyfile(root / "build" / "libiconv-1.18-source.zip", release / "libiconv-1.18-source.zip")
with tempfile.TemporaryDirectory(dir=root / "build") as temp:
    target = Path(temp) / "Installed"
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or len(z.namelist()) != len(files) + 1:
            raise ValueError("Corrupt portable archive")
        z.extractall(temp)
    portable = Path(temp) / "DocCheck"
    validate_tree(bundle, portable, {"portable.flag"})
    check_bundle(portable)
    smoke(portable / "DocCheck.exe")
    marker = target / "other.txt"
    if args.upgrade_from:
        if hashlib.sha256(args.upgrade_from.read_bytes()).hexdigest() not in previous_installers:
            raise ValueError("Unexpected installer digest")
        subprocess.run([args.upgrade_from, "/S", "/TEST", "/D=" + str(target)], timeout=150, check=True)
        if not (target / "DocCheck.exe").is_file():
            raise ValueError("Previous version missing")
        smoke(target / "DocCheck.exe")
        marker.write_text("keep", encoding="utf8")
    else:
        # No previous download is necessary in a fresh checkout. Seed a retired path
        # and a file that does not belong to DocCheck to test migration boundaries.
        legacy = target / "_internal/notices/Apache-2.0.txt"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("obsolete", encoding="utf8")
        marker.write_text("keep", encoding="utf8")
    for _ in range(2):
        subprocess.run([installer, "/S", "/TEST", "/D=" + str(target)], timeout=150, check=True, env=env)
        validate_tree(bundle, target, {"Uninstall.exe", "other.txt"})
        check_bundle(target)
        smoke(target / "DocCheck.exe")
        assert marker.read_text(encoding="utf8") == "keep"
    if args.upgrade_from:
        print("Verified upgrade with unchanged unrelated file and matching payload", flush=True)
    create_inventory(target, [installer, archive], nsis=nsis)
    subprocess.run([target / "Uninstall.exe", "/S", "/TEST"], timeout=90, check=True)
    for i in range(120):
        if not (target / "Uninstall.exe").exists():
            break
        time.sleep(0.25)
    assert marker.read_text(encoding="utf8") == "keep"
    assert [p for p in target.rglob("*") if p.is_file()] == [marker]
    print("Portable, install, update and uninstall passed", flush=True)
    subprocess.run([installer, "/S", "/TEST", "/D=" + str(target)], timeout=150, check=True, env=env)
    validate_tree(bundle, target, {"Uninstall.exe", "other.txt"})
    smoke(target / "DocCheck.exe")
    print("Clean reinstall passed", flush=True)
