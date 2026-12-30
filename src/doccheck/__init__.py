# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
import sys
from pathlib import Path

VERSION = "1.0.0"
BUILD_VERSION = VERSION
LICENSE_NAME = "Apache License, Version 2.0"
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
