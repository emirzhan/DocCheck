# Copyright 2026 emirzhan · FUNRL v1.0
"""Build a native, replaceable-library bundle on the target OS."""

import os
import subprocess
import sys
from pathlib import Path

from PyInstaller.__main__ import run

root = Path(__file__).resolve().parents[1]
os.chdir(root)
windows = sys.platform == "win32"
subprocess.run(
    [sys.executable, "scripts/notices.py", *(["--libiconv-source"] if windows else [])], check=True
)
args = [
    "--noconfirm",
    "--windowed",
    "--onedir",
    "--name",
    "DocCheck",
    "--paths",
    "src",
    "--log-level",
    "WARN",
    "--exclude-module",
    "lxml",
    "--exclude-module",
    "docx",
    "--exclude-module",
    "pytest",
    "--exclude-module",
    "tkinter",
    "--exclude-module",
    "pypdf",
    "--collect-all",
    "rapidfuzz",
    "--collect-all",
    "pypdfium2_raw",
    "--collect-data",
    "pypdfium2",
    "--add-data",
    "assets/fonts:assets/fonts",
]
for folder in ("templates", "locales", "assets/doccheck.svg", "assets/arrow.svg", "build/notices"):
    target = "assets" if folder.endswith(".svg") else Path(folder).name
    args += ["--add-data", f"{folder}:{target}"]
if windows:
    import tesserocr

    models = Path(sys.prefix) / "tessdata"
    if not models.is_dir():
        models = root / "tessdata"
    for name in ("eng", "kaz", "rus", "osd"):
        args += ["--add-data", f"{models / (name + '.traineddata')}:tessdata"]
    dlls = Path(tesserocr.__file__).parents[1] / "tesserocr.libs"
    args += ["--add-binary", f"{dlls}/*.dll:tesserocr.libs", "--icon", "assets/doccheck.ico"]
elif sys.platform == "darwin":
    args += ["--icon", "assets/doccheck.png", "--osx-bundle-identifier", "io.github.emirzhan.doccheck"]
run(args + ["src/main.py"])
