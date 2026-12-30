# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Check the official file, file headers, all UI languages and offline access."""

import hashlib
import os
import socket

import pytest
from packaging.licenses import canonicalize_license_expression
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPlainTextEdit, QPushButton

from doccheck import LICENSE_NAME, ROOT, demo
from doccheck.app import Window, bootstrap
from doccheck.licensing import OFFICIAL_SHA256, check_notices, documents
from doccheck.store import Store
from doccheck.widgets import LANGS


def test_canonical_license():
    raw = (ROOT / "LICENSE").read_bytes()
    assert len(raw) == 11358
    assert hashlib.sha256(raw).hexdigest() == OFFICIAL_SHA256
    assert raw.lstrip().startswith(b"Apache License\n")
    assert LICENSE_NAME.encode() in raw and b"Version 2.0, January 2004" in raw
    assert b"Copyright 2026 emirzhan" in (ROOT / "NOTICE").read_bytes()
    check_notices()


def test_source_references():
    reference = "Apache-2.0"
    assert canonicalize_license_expression(reference) == reference
    for folder in ("src", "scripts", "tests"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in {".py", ".nsi", ".sh", ".spec"}:
                lines = path.read_text(encoding="utf8").splitlines()[:3]
                assert any(f"SPDX-License-Identifier: {reference}" in s for s in lines), path
                assert any("Copyright 2026 emirzhan" in s for s in lines), path
    for path in (*ROOT.glob("README*.md"), ROOT / "LICENSE.ru.md", ROOT / "LICENSE.kk.md"):
        text = path.read_text(encoding="utf8")
        assert LICENSE_NAME in text and reference in text
        assert "https://www.apache.org/licenses/LICENSE-2.0" in text
        assert "NOTICE" in text


@pytest.mark.parametrize("lang", list(LANGS))
def test_license_dialog_without_network(lang, tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("unexpected network access")

    monkeypatch.setattr(socket.socket, "connect", offline)
    monkeypatch.setattr(socket, "getaddrinfo", offline)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = bootstrap()
    store = Store(tmp_path / "test.db")
    store.set("lang", lang)
    window = Window(store)
    window.show()
    try:
        for settings in (False, True):
            if settings:
                demo.generate(store, lang)
                window.rebuild()
                window.go("settings")
            app.processEvents()
            if settings:
                labels = [w.text() for w in window.findChildren(QLabel) if w.isVisible()]
                assert LICENSE_NAME in labels
                assert any("© 2026 emirzhan" in text for text in labels)
                assert any("LGPL-3.0.txt" in text for text in labels)
            action = next(
                b
                for b in window.findChildren(QPushButton)
                if b.isVisible() and b.text() == window.t("license")
            )
            seen = []

            def inspect():
                dialog = QApplication.activeModalWidget()
                try:
                    box = dialog.findChild(QComboBox)
                    body = dialog.findChild(QPlainTextEdit)
                    for i in range(box.count()):
                        box.setCurrentIndex(i)
                        seen.append((box.currentText(), body.toPlainText(), body.isReadOnly()))
                finally:
                    dialog.reject()

            QTimer.singleShot(15, inspect)
            action.click()
            assert seen == [
                (title, path.read_text(encoding="utf-8-sig"), True)
                for title, path in documents(lang, window.t)
            ]
            assert seen[0][1].lstrip().startswith("Apache License")
            assert any(title == "NOTICE" and "2026 emirzhan" in body for title, body, _ in seen)
    finally:
        window.close()
        app.processEvents()
