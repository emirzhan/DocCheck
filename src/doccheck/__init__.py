# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
import sys
from pathlib import Path

VERSION = "0.9.0-beta.1"
BUILD_VERSION = VERSION + "+polyform"
LICENSE_NAME = "PolyForm Internal Use License 1.0.0"
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
