# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Build and check native packages on the target OS."""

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
run(["--noconfirm", "--log-level", "WARN", "scripts/DocCheck.spec"])
subprocess.run([sys.executable, "scripts/check_bundle.py", "dist/DocCheck"], check=True)
