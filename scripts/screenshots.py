# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Capture actual Qt widgets using a temporary demonstration workspace."""

import sys
import tempfile
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from doccheck import ROOT, demo
from doccheck.app import Window, bootstrap
from doccheck.store import Store

app = bootstrap()
im = QImage(256, 256, QImage.Format_ARGB32)
im.fill(Qt.transparent)
p = QPainter(im)
QSvgRenderer(str(ROOT / "assets/doccheck.svg")).render(p)
p.end()
im.save(str(ROOT / "assets/doccheck.png"))
Image.open(ROOT / "assets/doccheck.png").save(
    ROOT / "assets/doccheck.ico", sizes=[(x, x) for x in (16, 24, 32, 48, 64, 128, 256)]
)
with tempfile.TemporaryDirectory() as tmp:
    for lang in ("ru", "kk", "en"):
        (Path(tmp) / lang).mkdir()
        s = Store(Path(tmp) / lang / "data.db")
        s.set("lang", lang)
        demo.generate(s, lang)
        w = Window(s)
        w.show()
        for page in ("home", "matrix", "reports", "reminders", "documents") if lang == "ru" else ("home",):
            w.go(page)
            for i in range(4):
                app.processEvents()
            assert w.grab().save(str(ROOT / "screenshots" / f"{lang}-{page}.png"))
        w.close()
