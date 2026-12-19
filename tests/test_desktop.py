# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Functional desktop flows. Do not touch the user's profile or launch a mail app."""

import json
import os
import time

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QLineEdit, QPushButton

from doccheck import ROOT, demo, exchange
from doccheck.app import Window, bootstrap
from doccheck.store import Store, totals
from doccheck.widgets import LANGS, NAV


@pytest.fixture(scope="module")
def app():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    return bootstrap()


def press(parent, caption):
    QApplication.processEvents()
    button = next(
        b for b in parent.findChildren(QPushButton) if b.text().strip() == caption and b.isVisible()
    )
    QTest.mouseClick(button, Qt.LeftButton)
    QApplication.processEvents()


def wait_job(w):
    deadline = time.monotonic() + 15
    while w.job and time.monotonic() < deadline:
        QTest.qWait(20)
    assert not w.job


def on_dialog(callback):
    """Wait for the dialog itself, even if repainting takes longer than one timer tick."""
    deadline = time.monotonic() + 10

    def inspect():
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QDialog):
            try:
                callback()
            finally:
                if dialog.isVisible():
                    dialog.reject()
        elif time.monotonic() < deadline:
            QTimer.singleShot(15, inspect)
        else:
            pytest.fail("Expected modal dialog did not open")

    QTimer.singleShot(15, inspect)


@pytest.mark.parametrize("language", list(LANGS))
def test_demo_languages(app, tmp_path, language):
    s = Store(tmp_path / "db")
    s.set("lang", language)
    s.set("dark", language == "en")
    w = Window(s)
    w.show()
    app.processEvents()
    press(w, w.t("demo"))
    assert totals(w.cells) == (21, 30, 70)
    for key in NAV:
        w.nav[key].click()
        app.processEvents()
        assert w.page == key and w.nav[key].isChecked()
        assert not w.grab().isNull()
    w.go("matrix")
    assert w.grid.model().rowCount() == 6 and w.grid.model().columnCount() == 7
    w.search.setText("Альфа")
    w.draw()
    assert w.grid.model().rowCount() == 1
    w.go("duplicates")
    assert w.grid.model().rowCount() == 1
    w.go("missing")
    assert w.grid.model().rowCount() == 9
    w.go("reminders")
    w.grid.selectRow(0)

    def copy():
        dialog = app.activeModalWidget()
        if isinstance(dialog, QDialog):
            press(dialog, w.t("copy"))

    on_dialog(copy)
    press(w, w.t("draft"))
    body = app.clipboard().text()
    assert w.rules[3]["name"] in body and w.rules[0]["name"] not in body
    w.close()
    app.processEvents()
    s = Store(tmp_path / "db")
    assert s.get("lang") == language and totals(s.snapshot()[0]) == (21, 30, 70)
    s.close()


def test_workflow(app, tmp_path, monkeypatch):
    s = Store(tmp_path / "app.db")
    w = Window(s)
    w.show()
    w.confirm = lambda text: True
    errors = []
    w.fail = errors.append

    def create():
        d = app.activeModalWidget()
        d.findChild(QLineEdit).setText("Test")
        press(d, w.t("ok"))

    on_dialog(create)
    press(w, w.t("new"))
    assert s.pid
    w.go("org")
    data = tmp_path / "contacts.xlsx"
    exchange.export(data, "Contacts", ["Name", "BIN"], [["Север", "001200300400"]])
    table = exchange.read_table(data)
    on_dialog(lambda: press(app.activeModalWidget(), w.t("import")))
    w.mapping("org", str(data), exchange.sheets(data), table)
    assert w.orgs[0]["bin"] == "001200300400"
    w.go("rule")

    def add():
        d = app.activeModalWidget()
        d.findChildren(QLineEdit)[0].setText("Invoice")
        press(d, w.t("ok"))

    on_dialog(add)
    press(w, w.t("add"))
    assert totals(w.cells) == (0, 1, 0)
    file = tmp_path / "invoice.txt"
    file.write_text("Север Invoice " + s.month, encoding="utf8")
    w.add_paths([str(file)])
    wait_job(w)
    assert not errors and totals(w.cells) == (1, 1, 100)
    assert not exchange.reminder(w.orgs[0], s.month, w.cells)[1]
    w.go("reports")
    report = tmp_path / "result.xlsx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(report), "Excel (*.xlsx)"))
    press(w, w.t("export"))
    wait_job(w)
    assert report.exists() and not errors
    w.close()


def test_close_while_scanning(app, tmp_path, monkeypatch):
    s = Store(tmp_path / "app.db")
    demo.generate(s, "ru")
    w = Window(s)
    w.show()
    w.confirm = lambda text: True

    def slow(self, progress, force):
        for n in range(200):
            time.sleep(0.002)
            if not progress(n):
                return None
        return 0, 0

    monkeypatch.setattr(Store, "scan", slow)
    w.scan()
    w.toggle()
    assert w.job.paused
    w.close()
    app.processEvents()
    s = Store(tmp_path / "app.db")
    assert totals(s.snapshot()[0]) == (21, 30, 70)
    s.close()


def test_catalogues():
    catalogs = [json.loads((ROOT / "locales" / f"{k}.json").read_text(encoding="utf8")) for k in LANGS]
    assert all(set(c) == set(catalogs[0]) and set(NAV) <= set(c) and all(c.values()) for c in catalogs)
