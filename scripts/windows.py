# Copyright 2026 emirzhan · FUNRL v1.0
"""Package and exercise both Windows distributions in isolated paths."""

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
release = root / "release"
release.mkdir(exist_ok=True)
bundle = root / "dist" / "DocCheck"
exe = bundle / "DocCheck.exe"
env = dict(os.environ, QT_QPA_PLATFORM="offscreen")


def smoke(path):
    subprocess.run(
        [path, "--smoke"], env=env, timeout=120, check=True, creationflags=subprocess.CREATE_NO_WINDOW
    )
    print("Passed application check", path, flush=True)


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
compiler = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path(os.environ["ProgramFiles(x86)"]) / "NSIS" / "makensis.exe"
)
subprocess.run([compiler, "/V2", "scripts/setup.nsi"], check=True)
shutil.copyfile(root / "build" / "libiconv-1.18-source.zip", release / "libiconv-1.18-source.zip")
with tempfile.TemporaryDirectory(dir=root / "build") as temp:
    target = Path(temp) / "Installed"
    with zipfile.ZipFile(archive) as z:
        z.extractall(temp)
    smoke(Path(temp) / "DocCheck" / "DocCheck.exe")
    marker = target / "other.txt"
    for _ in range(2):
        subprocess.run([installer, "/S", "/TEST", "/D=" + str(target)], timeout=150, check=True)
        smoke(target / "DocCheck.exe")
        marker.write_text("keep", encoding="utf8")
    subprocess.run([target / "Uninstall.exe", "/S", "/TEST"], timeout=90, check=True)
    for i in range(120):
        if not (target / "Uninstall.exe").exists():
            break
        time.sleep(0.25)
    assert marker.read_text(encoding="utf8") == "keep" and not (target / "DocCheck.exe").exists()
    print("Portable, install, update and uninstall passed", flush=True)
