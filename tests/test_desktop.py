# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Functional desktop flows. Do not touch the user's profile or launch a mail app."""

import json
import os
import sqlite3
import sys
import time
from threading import Event

import pytest
from PySide6.QtCore import QEvent, QLocale, QLockFile, QStandardPaths, Qt, QThread, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
)

from doccheck import ROOT, demo, exchange
from doccheck.app import Window, bootstrap, catalogue, main
from doccheck.store import Store, totals
from doccheck.widgets import LANGS, NAV, Ring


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
    assert w.search.accessibleName() == w.t("search")
    assert w.t("workspace") in w.projects.accessibleName()
    assert w.findChild(Ring).accessibleName() == w.t("complete") + " 70%"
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
    wait_job(w)
    assert not w.isVisible()
    app.processEvents()
    s = Store(tmp_path / "app.db")
    assert totals(s.snapshot()[0]) == (21, 30, 70)
    s.close()


def test_catalogues():
    catalogs = [json.loads((ROOT / "locales" / f"{k}.json").read_text(encoding="utf8")) for k in LANGS]
    assert all(set(c) == set(catalogs[0]) and set(NAV) <= set(c) and all(c.values()) for c in catalogs)


def test_close_when_scan_finished_during_confirmation(app, tmp_path):
    s = Store(tmp_path / "app.db")
    demo.generate(s, "en")
    w = Window(s)
    w.show()
    w.scan()

    def confirm(_text):
        wait_job(w)
        return True

    w.confirm = confirm
    assert w.close()
    assert w.closing and not w.isVisible()


def test_close_waits_asynchronously_for_current_file(app, tmp_path):
    s = Store(tmp_path / "app.db")
    demo.generate(s, "en")
    w = Window(s)
    w.show()
    w.confirm = lambda _: True
    release = Event()
    results = []
    w.task(lambda p: release.wait(3), results.append, scan=True)
    try:
        assert not w.close()
        assert w.isVisible() and w.job.cancelled and w.job.isRunning()
        assert not w.close()
    finally:
        release.set()
        wait_job(w)
    assert not w.isVisible() and not results


def test_job_finishes_on_gui_thread(app, tmp_path):
    s = Store(tmp_path / "app.db")
    s.create("Test", "2026-01")
    w = Window(s)
    w.show()
    seen = []
    gui = app.thread()

    def work(progress):
        seen.append(("worker", QThread.currentThread() == gui))
        return progress(25)

    def finish(result):
        seen.append(("finish", QThread.currentThread() == gui, result))

    w.task(work, finish, scan=True)
    wait_job(w)
    assert seen == [("worker", False), ("finish", True, True)]
    assert w.main.isEnabled() and not w.progress.isVisible()
    w.close()


def test_folder_action_and_dialog_lifetime(app, tmp_path, monkeypatch):
    s = Store(tmp_path / "app.db")
    s.create("Test", "2026-01")
    w = Window(s)
    w.show()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))

    def edit():
        dialog = app.activeModalWidget()
        fields = {f.accessibleName(): f for f in dialog.findChildren(QLineEdit)}
        fields[w.t("name")].setText("Company")
        fields[w.t("folder")].actions()[0].trigger()
        press(dialog, w.t("ok"))

    on_dialog(edit)
    w.edit("org")
    assert s.items("org")[0]["folder"] == str(tmp_path)
    for _ in range(2):
        on_dialog(lambda: app.activeModalWidget().reject())
        w.show_license()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    assert not w.findChildren(QDialog)
    w.close()


def test_import_rechecks_preview_after_header_edit(app, tmp_path):
    s = Store(tmp_path / "app.db")
    s.create("Test", "2026-01")
    w = Window(s)
    w.show()
    w.confirm = lambda _: True
    data = tmp_path / "org.csv"
    data.write_text("Name,BIN\nOld,111\nName,BIN\nNew,222\n", encoding="utf8")
    before_save = []

    def revise():
        dialog = app.activeModalWidget()
        dialog.findChild(QSpinBox).setValue(3)
        press(dialog, w.t("import"))
        before_save.append(s.items("org"))
        if dialog.isVisible():
            press(dialog, w.t("import"))

    on_dialog(revise)
    w.mapping("org", str(data), exchange.sheets(data), exchange.read_table(data, header=1))
    assert before_save == [[]]
    assert [row["name"] for row in s.items("org")] == ["New"]
    w.close()


def test_search_and_rescan_preserve_form_state(app, tmp_path):
    s = Store(tmp_path / "app.db")
    demo.generate(s, "en")
    w = Window(s)
    w.show()

    def control(cls, key):
        app.processEvents()
        return next(
            x for x in w.content.findChildren(cls) if x.isVisible() and x.accessibleName() == w.t(key)
        )

    w.go("reports")
    kind = control(QComboBox, "reports")
    kind.setCurrentIndex(kind.findData("individual"))
    kind.activated.emit(kind.currentIndex())
    org = control(QComboBox, "organization")
    org.setCurrentIndex(2)
    org.activated.emit(org.currentIndex())
    w.search.setText("test")
    w.update_results()
    assert control(QComboBox, "reports").currentData() == "individual"
    assert control(QComboBox, "organization").currentIndex() == 2
    w.go("reminders")
    control(QPlainTextEdit, "message").setPlainText("test {documents}")
    w.refresh(keep_filters=True)
    assert control(QPlainTextEdit, "message").toPlainText() == "test {documents}"
    assert not s.get("message:" + w.lang)
    w.go("settings")
    control(QLineEdit, "model").setText("test")
    w.scan(silent=True)
    wait_job(w)
    assert control(QLineEdit, "model").text() == "test"
    assert not s.get("model")
    w.close()


@pytest.mark.parametrize("language", list(LANGS))
def test_invalid_template_does_not_replace_saved_text(app, tmp_path, monkeypatch, language):
    s = Store(tmp_path / "app.db")
    s.create("Example", "2026-01")
    s.set("lang", language)
    key = "message:" + language
    s.set(key, "saved {documents}")
    w = Window(s)
    w.show()
    w.go("reminders")
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda _, exc, tb: errors.append(str(exc)))
    field = w.content.findChild(QPlainTextEdit)
    for bad in ("{documents}{documents}", "{unknown} {documents}", "{{documents}}"):
        field.setPlainText(bad)
        press(w, w.t("ok"))
        assert errors.pop() == exchange.TEXT[language]["bad_template"]
        assert s.get(key) == "saved {documents}"
    field.setPlainText("{name}\n{documents}")
    press(w, w.t("ok"))
    assert not errors and s.get(key) == "{name}\n{documents}"
    w.close()


def test_open_draft_survives_pending_search(app, tmp_path):
    s = Store(tmp_path / "app.db")
    demo.generate(s, "ru")
    w = Window(s)
    w.show()
    w.go("reminders")
    w.content.findChild(QPlainTextEdit).setPlainText("Current draft\n{documents}")
    w.grid.selectRow(0)
    copied = []

    def copy_after_refresh():
        dialog = app.activeModalWidget()
        w.update_results()
        app.sendPostedEvents(None, QEvent.DeferredDelete)
        press(dialog, w.t("copy"))
        copied.append(app.clipboard().text())

    on_dialog(copy_after_refresh)
    press(w, w.t("draft"))
    assert copied and copied[0].startswith("Current draft\n1. ")
    w.close()


def test_undo_is_scoped_to_period(app, tmp_path, monkeypatch):
    s = Store(tmp_path / "app.db")
    first = s.create("Test", "2026-01")
    w = Window(s)
    w.show()
    w.copies[first] = ["previous"]
    prompts = []
    w.confirm = prompts.append
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: "")
    w.change_period(s.create("Test", "2026-02", new=False))
    w.sort_files()
    assert not prompts
    w.change_period(first)
    w.sort_files()
    assert prompts == [w.t("undo") + "?"]
    w.close()


@pytest.mark.parametrize("language", list(LANGS))
def test_startup_errors_are_localized(app, tmp_path, monkeypatch, language):
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda *_: str(tmp_path))
    monkeypatch.setattr(QLocale, "system", lambda: QLocale(language))
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _, title, text: messages.append(text))
    lock = QLockFile(str(tmp_path / "session.lock"))
    assert lock.tryLock(100)
    try:
        assert main() == 1
    finally:
        lock.unlock()
    database = tmp_path / "projects.sqlite"
    database.write_bytes(b"not a database")
    assert main() == 1
    database.write_bytes(b"")
    db = sqlite3.connect(database)
    db.execute("PRAGMA user_version=99")
    db.close()
    assert main() == 1
    words = catalogue(language)
    assert messages == [words[key] for key in ("session_locked", "store_error", "version")]


def test_restore_with_wrong_password_preserves_current_project(app, tmp_path, monkeypatch):
    s = Store(tmp_path / "app.db")
    s.create("Original", "2026-01")
    backup = tmp_path / "copy.dcbackup"
    s.backup(backup, "secret")
    current = s.create("Current", "2026-02")
    w = Window(s)
    w.confirm = lambda _: True
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(backup), ""))
    monkeypatch.setattr(QInputDialog, "getText", lambda *_: ("wrong", True))
    with pytest.raises(ValueError, match="bad_backup"):
        w.backup(True)
    assert s.pid == current and len(s.projects()) == 2
    w.close()
