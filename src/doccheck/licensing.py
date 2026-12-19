# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Offline access to the project's license and upstream library terms."""

import hashlib
import sys

from . import ROOT

NOTICES = ROOT / "notices" if getattr(sys, "frozen", False) else ROOT
LIBRARIES = NOTICES if getattr(sys, "frozen", False) else ROOT / "assets/licenses"
OFFICIAL_SHA256 = "120ae34213c742ce7e844ce534e383c42c900b688b1061e4b2c08e1840ceacf2"


def library_credit():
    qt = (
        "Qt, PySide6, Shiboken6 6.12.1 © The Qt Company Ltd. and other contributors"
        " · LGPLv3 · LGPL-3.0.txt, GPL-3.0.txt"
    )
    if sys.platform == "win32":
        return qt + (
            "\nGNU libiconv © 1999–2024, libcharset © 2000–2006, 2008–2019"
            " Free Software Foundation, Inc. · LGPL-2.1.txt"
        )
    return qt


def documents(lang, translate):
    items = [(translate("license_text"), NOTICES / "LICENSE")]
    if lang in ("ru", "kk"):
        items.append((translate("license_notes"), NOTICES / f"LICENSE.{lang}.md"))
    items.extend(
        [
            (translate("third_party"), NOTICES / "THIRD_PARTY_NOTICES.md"),
            ("COPYRIGHT.md", NOTICES / "COPYRIGHT.md"),
        ]
    )
    items.extend((name, LIBRARIES / name) for name in ("LGPL-3.0.txt", "GPL-3.0.txt", "LGPL-2.1.txt"))
    return items


def check_notices():
    """Build and smoke tests only. No license checks during ordinary use."""
    if hashlib.sha256((NOTICES / "LICENSE").read_bytes()).hexdigest() != OFFICIAL_SHA256:
        raise ValueError("Unexpected PolyForm text")
    for lang in ("en", "ru", "kk"):
        for _, path in documents(lang, str):
            if not path.read_text(encoding="utf-8-sig").strip():
                raise ValueError(f"Empty notice: {path.name}")
