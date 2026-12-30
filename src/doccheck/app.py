# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
import json
import os
import sqlite3
import sys
import time
from html import escape
from pathlib import Path

import regex
from PySide6.QtCore import QDate, QLocale, QLockFile, QSize, QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDateEdit,
    QFileDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
)

from . import ROOT, demo, exchange
from .forms import Forms
from .pages import Pages
from .store import Store, matrix, totals
from .widgets import COLORS, LANGS, NAV, Ring, box, btn, combo, icon, label, panel, scroll, theme


def catalogue(language):
    return json.loads((ROOT / "locales" / f"{language}.json").read_text(encoding="utf8"))


class Job(QThread):
    count = Signal(int)

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.cancelled = False
        self.paused = False
        self.result = self.error = None

    def progress(self, n):
        if n % 25 == 0:
            self.count.emit(n)
        while self.paused and not self.cancelled:
            time.sleep(0.1)
        return not self.cancelled

    def run(self):
        try:
            self.result = self.work(self.progress)
        except Exception as e:
            self.error = e


class Window(Forms, Pages, QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.job = None
        self.closing = False
        self.copies = {}
        self.page = "home"
        self.setWindowTitle("DocCheck")
        self.setWindowIcon(QIcon(str(ROOT / "assets/doccheck.svg")))
        self.resize(1320, 830)
        self.setMinimumSize(920, 630)
        self.setAcceptDrops(True)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.monitor)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self.update_results)
        for shortcut, func in [
            ("Ctrl+F", lambda: self.search.setFocus() if self.store.pid else None),
            ("F5", lambda: self.scan() if self.store.pid else None),
            ("Ctrl+N", lambda: self.create()),
            ("Ctrl+M", lambda: self.go("matrix") if self.store.pid else None),
        ]:
            QShortcut(QKeySequence(shortcut), self, activated=func)
        self.rebuild()

    def t(self, k):
        return self.words.get(k, k)

    def button(self, k, fn, primary=False):
        return btn(self.t(k), fn, "primary" if primary else "")

    def info(self, text):
        self.statusBar().showMessage(str(text), 12000)

    def fail(self, e):
        if isinstance(e, sqlite3.IntegrityError):
            msg = "exists"
        elif isinstance(e, FileNotFoundError):
            msg = "not_found"
        elif isinstance(e, PermissionError):
            msg = "access"
        elif isinstance(e, regex.error):
            msg = "bad_rule"
        elif isinstance(e, ValueError) and str(e) in ("name", "minimum", "frequency", "email"):
            msg = self.t("invalid") + " " + self.t(str(e))
        elif str(e) in self.words or str(e) in exchange.TEXT[self.lang].values():
            msg = str(e)
        elif isinstance(e, (ValueError, KeyError, TypeError)):
            msg = "invalid"
        else:
            msg = "failed"
        QMessageBox.warning(self, "DocCheck", self.t(msg))

    def confirm(self, text):
        prompt = QMessageBox(self)
        prompt.setTextFormat(Qt.PlainText)
        prompt.setText(text)
        yes = prompt.addButton(self.t("confirm"), QMessageBox.AcceptRole)
        no = prompt.addButton(self.t("stop"), QMessageBox.RejectRole)
        prompt.setDefaultButton(no)
        prompt.exec()
        prompt.deleteLater()
        return prompt.clickedButton() == yes

    def rebuild(self):
        s = self.store
        self.page_state = {}
        self.lang = s.get("lang", "ru")
        if not isinstance(self.lang, str) or self.lang not in LANGS:
            self.lang = "ru"
        self.words = catalogue(self.lang)
        t = self.t
        dark = s.get("dark", False)
        theme(QApplication.instance(), dark, s.get("scale", 100))
        self.timer.stop()
        self.search_timer.stop()
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(36, 36))
        self.brand = box(logo, label("DocCheck", "title"), None, pad=5)
        if not s.pid:
            lang = combo(LANGS, self.lang)
            lang.setAccessibleName(t("language"))

            def change():
                s.set("lang", lang.currentData())
                self.rebuild()

            lang.activated.connect(change)
            card = panel(
                self.brand,
                label(t("welcome"), "title", True),
                label(t("intro"), "sub", True),
                lang,
                self.button("new", self.create, True),
                self.button("demo", self.demo),
                self.button("restore", lambda: self.backup(True)),
                self.button("license", self.show_license),
                label(t("local"), "sub"),
            )
            card.setFixedWidth(490)
            self.setCentralWidget(box(None, box(None, card, None, vertical=True), None))
            return
        self.nav = {}
        side = [self.brand]
        for key in NAV:
            if key in ("home", "review", "reminders"):
                side.append(
                    label(
                        t({"home": "manage", "review": "control", "reminders": "tools"}[key]).upper(),
                        "group",
                    )
                )
            b = btn("  " + t(key), lambda k=key: self.go(k), "nav")
            b.setIcon(icon(key, "#add8cb" if dark else "#4a7068"))
            b.setIconSize(QSize(19, 19))
            b.setCheckable(True)
            self.nav[key] = b
            side.append(b)
        side.extend([None, label("  ●   " + t("local"), "sub")])
        sidebar = scroll(box(*side, vertical=True, pad=13, spacing=3, name="side"))
        sidebar.setFixedWidth(max(215, max(x.sizeHint().width() for x in self.nav.values()) + 42))
        self.projects = combo({p: f"{n}   /   {m}" for n, m, p in s.projects()}, s.pid)
        self.projects.setAccessibleName(t("workspace") + " / " + t("period"))
        self.projects.setMaximumWidth(355)
        self.projects.activated.connect(self.switch)
        add = btn("+", self.create)
        add.setToolTip(t("new") + "  Ctrl+N")
        add.setAccessibleName(t("new"))
        self.search = QLineEdit()
        self.search.setAccessibleName(t("search"))
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(t("search") + "   Ctrl+F")
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(lambda: self.search_timer.start(180))
        self.search.returnPressed.connect(lambda: self.go("documents", retain=True))
        run = self.button("scan", self.scan, True)
        run.setToolTip("F5")
        run.setIcon(icon("rule", "#ffffff"))
        head = box(
            self.projects,
            add,
            self.button("new_period", lambda: self.create(False)),
            None,
            (self.search, 1),
            run,
            name="head",
            pad=15,
        )
        self.content = box(vertical=True, pad=22, spacing=14, name="main")
        self.main = box(sidebar, (box(head, (self.content, 1), vertical=True, spacing=0), 1), spacing=0)
        self.progress_label = label("")
        self.pause = self.button("pause", self.toggle)
        self.stop = self.button("stop", self.cancel)
        self.progress = box(self.progress_label, None, self.pause, self.stop, pad=8)
        self.progress.hide()
        self.setCentralWidget(box((self.main, 1), self.progress, vertical=True, spacing=0))
        self.refresh()
        interval = s.get(f"watch{s.pid}", 0)
        if interval:
            self.timer.start(interval * 60000)

    def switch(self):
        self.store.switch(self.projects.currentData())
        self.page = "home"
        self.rebuild()

    def create(self, new=True):
        if self.job:
            return
        t = self.t
        d = self.dialog("new" if new else "new_period")
        field = QLineEdit()
        field.setAccessibleName(t("name"))
        month = QDateEdit(QDate.currentDate().addMonths(-1))
        month.setAccessibleName(t("month"))
        month.setDisplayFormat("yyyy-MM")
        if new:
            d.layout().addWidget(box(label(t("name")), field))
        d.layout().addWidget(box(label(t("month")), month))

        def save():
            self.store.create(field.text() if new else "period", month.date().toString("yyyy-MM"), new)
            d.accept()
            self.page = "home"
            self.rebuild()

        d.layout().addWidget(self.button("ok", save, True))
        d.exec()

    def demo(self):
        demo.generate(self.store, self.lang)
        self.rebuild()

    def go(self, page, retain=False, filter_by=None):
        if self.job:
            return
        self.page = page
        self.page_state = {}
        self.filter_by = filter_by
        if not retain:
            self.search.clear()
        self.search_timer.stop()
        self.draw()

    def refresh(self, keep_filters=False):
        s = self.store
        self.orgs = s.items("org")
        self.rules = s.items("rule")
        self.cells, self.docs = s.snapshot()
        if keep_filters:
            self.update_results()
        else:
            self.filter_by = None
            self.draw()

    def update_results(self):
        # Search and background scans must not replace unsaved preferences.
        if self.page != "settings":
            self.draw()

    def matches(self, *values):
        return not self.query or any(self.query in str(x).casefold() for x in values)

    def draw(self):
        if not self.store.pid:
            return
        self.query = self.search.text().strip().casefold()
        for k, b in self.nav.items():
            b.setChecked(k == self.page)
        self.body = self.content.layout()
        while self.body.count():
            x = self.body.takeAt(0).widget()
            if x:
                x.hide()
                x.deleteLater()
        self.actions = box(label(self.t(self.page), "title"), None)
        self.body.addWidget(self.actions)
        getattr(self, "show_" + self.page, self.files_page)()

    def tools(self, *buttons):
        for b in buttons:
            self.actions.layout().addWidget(b)

    def show_home(self):
        t = self.t
        orgs = [o for o in self.orgs if self.matches(*o.values())]
        ids = {o["id"] for o in orgs}
        cells = [c for c in self.cells if c["org"] in ids]
        docs = [d for d in self.docs if not self.query or d["org"] in ids]
        done, total, pct = totals(cells)
        grouped = {o["id"]: [] for o in orgs}
        for c in cells:
            grouped[c["org"]].append(c)
        summary = [(o, totals(grouped[o["id"]])) for o in orgs]
        closed = sum(a == n and n > 0 for _, (a, n, _) in summary)
        self.tools(
            self.button("folders", self.add_folder), self.button("matrix", lambda: self.go("matrix"))
        )

        def metric(key, num, page, tag=None):
            b = btn("", lambda: self.go(page, filter_by=tag), "metric")
            b.setAccessibleName(f"{t(key)} {num}")
            line = QVBoxLayout(b)
            line.setContentsMargins(16, 12, 16, 12)
            line.addWidget(label(t(key), "sub"))
            big = label(str(num), "title")
            if key in COLORS:
                big.setStyleSheet("color:" + ("#79d3ba" if self.store.get("dark") else COLORS[key][0]))
            line.addWidget(big)
            b.setMinimumHeight(86)
            return (b, 1)

        cards = box(
            metric("org", len(orgs), "org"),
            metric("expected", total, "matrix"),
            metric("received", done, "matrix", "received"),
            metric("missing", total - done, "missing"),
            metric("review", sum(self.in_queue(d) for d in docs), "review"),
        )
        ring = Ring(pct, lambda: self.go("matrix"))
        ring.setAccessibleName(f"{t('complete')} {pct}%" if total else t("no_requirements"))
        left = panel(
            label(t("complete"), "heading"),
            box(
                ring,
                (
                    box(
                        label(f"{done} / {total}" if total else t("no_requirements"), "heading"),
                        label(t("received"), "sub"),
                        label(f"{closed} / {len(orgs)}", "heading"),
                        label(t("closed"), "sub", True),
                        vertical=True,
                    ),
                    1,
                ),
            ),
            box(
                self.button("duplicates", lambda: self.go("duplicates")),
                label(sum(self.is_dup(d) for d in docs), "heading"),
                None,
            ),
            box(
                self.button("expired", lambda: self.go("expiry", filter_by="expired")),
                label(sum("expired" in d["flags"] for d in docs), "heading"),
                None,
            ),
            box(
                self.button("error", lambda: self.go("documents", filter_by="error")),
                label(sum(d["status"] == "error" for d in docs), "heading"),
                None,
            ),
            None,
        )
        right = [label(t("org"), "heading")]
        for o, (a, n, p) in sorted(summary, key=lambda x: x[1][-1] or 0)[:7]:
            bar = QProgressBar()
            bar.setValue(p or 0)
            bar.setTextVisible(False)
            b = btn(o["name"], lambda i=o["id"]: self.go("matrix", filter_by=i), "nav")
            b.setMaximumWidth(205)
            b.setMinimumWidth(100)
            b.setToolTip("<p>" + escape(o["name"]) + "</p>")
            right.append(box((b, 4), (bar, 3), label(f"{a} / {n}   ·   {p}%" if n else "—")))
        if not total:
            right.extend(
                [
                    label(t("start"), "sub", True),
                    self.button("org", lambda: self.go("org")),
                    self.button("template", lambda: self.go("template")),
                ]
            )
        trend = [label(t("trend"), "heading")]
        periods = self.store.db.execute(
            "SELECT month,id FROM period WHERE workspace=? ORDER BY month DESC", (self.store.wid,)
        )
        for month, pid in periods:
            part = (
                cells
                if pid == self.store.pid
                else matrix(orgs, self.rules, self.store.documents(pid), month)
            )
            a, n, p = totals(part)
            bar = QProgressBar()
            bar.setValue(p or 0)
            bar.setTextVisible(False)
            trend.append(
                box(
                    btn(month, lambda i=pid: self.change_period(i), "nav"),
                    (bar, 1),
                    label(f"{p}%" if n else "—"),
                )
            )
        due = sorted(
            (c for c in cells if c["required"] and not c["complete"] and c["deadline"]),
            key=lambda c: c["deadline"],
        )
        deadlines = [label(t("nearest"), "heading")] + [
            btn(
                c["deadline"] + "   ·   " + c["organization"] + "   /   " + c["name"],
                lambda x=c: self.cell_detail(x),
                "nav",
            )
            for c in due[:4]
        ]
        if not due:
            deadlines.append(label(t("none"), "sub"))
        self.body.addWidget(
            scroll(
                box(
                    cards,
                    box((left, 4), (panel(*right, None), 6)),
                    box((panel(*trend, None), 4), (panel(*deadlines, None), 6)),
                    None,
                    vertical=True,
                    spacing=15,
                )
            )
        )

    def change_period(self, pid):
        self.store.switch(pid)
        self.rebuild()

    def task(self, work, finish, scan=False):
        if self.job:
            return
        self.main.setEnabled(False)
        self.progress.show()
        self.pause.setVisible(scan)
        self.stop.setVisible(scan)
        self.pause.setText(self.t("pause"))
        self.progress_label.setText("…")
        j = self.job = Job(work)
        j.count.connect(lambda n: self.progress_label.setText(f"{self.t('scanning')}  {n}"))

        def complete():
            self.job = None
            j.deleteLater()
            if self.closing:
                self.close()
                return
            self.main.setEnabled(True)
            self.progress.hide()
            if j.error:
                self.fail(j.error)
            elif not j.cancelled:
                finish(j.result)
            elif scan:
                self.refresh(keep_filters=True)

        j.finished.connect(complete)
        j.start()

    def toggle(self):
        if self.job:
            self.job.paused = not self.job.paused
            self.pause.setText(self.t("resume" if self.job.paused else "pause"))

    def cancel(self):
        if self.job:
            self.job.cancelled = True

    def monitor(self):
        if not self.closing and not self.job and not QApplication.activeModalWidget():
            self.scan(silent=True)

    def scan(self, force=False, silent=False):
        if self.job:
            return
        if not self.store.sources() and not any(o["folder"] for o in self.orgs) and not self.docs:
            if not silent:
                self.go("documents")
                self.info(self.t("no_sources"))
            return

        def work(progress):
            s = Store(self.store.path)
            try:
                return s.scan(progress, force)
            finally:
                s.close()

        def finish(result):
            self.refresh(keep_filters=True)
            self.info(f"{self.t('done')}   ·   {result[1]} / {result[0]}")
            if silent and result[1]:
                QApplication.alert(self, 4000)

        self.task(work, finish, True)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.t("folder"))
        if folder:
            self.add_paths([folder])

    def add_paths(self, paths):
        if paths:
            self.store.source(paths)
            self.go("documents")
            self.scan()

    def dragEnterEvent(self, event):
        if (
            self.store.pid
            and not self.job
            and event.mimeData().hasUrls()
            and all(u.isLocalFile() for u in event.mimeData().urls())
        ):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.store.pid and not self.job:
            self.add_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    def closeEvent(self, event):
        job = self.job
        if job:
            event.ignore()
            if self.closing:
                return
            if not self.stop.isVisible():
                self.info(self.t("busy"))
                return
            if not self.confirm(self.t("stop_scan")):
                return
            # The confirmation dialog runs a nested event loop. The scan may have finished.
            if self.job is job:
                self.closing = True
                self.search_timer.stop()
                self.timer.stop()
                self.progress.setEnabled(False)
                self.progress_label.setText(self.t("busy"))
                job.cancelled = True
                return  # The finished signal closes the window after the current file.
            if self.job:
                return
        self.closing = True
        self.search_timer.stop()
        self.timer.stop()
        self.store.close()
        event.accept()


def bootstrap():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("DocCheck")
    if sys.platform == "win32" and app.platformName() == "offscreen":
        for font in ("segoeui", "segoeuib", "seguisb", "seguisym"):
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / f"{font}.ttf"))
        app.setFont(QFont("Segoe UI", 10))
    return app


def main():
    app = bootstrap()
    if "--smoke" in sys.argv:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as test:
            s = Store(Path(test) / "test.db")
            demo.generate(s, "ru")
            window = Window(s)
            for k in NAV:
                window.go(k)
                app.processEvents()
                window.grab()
            ok = totals(window.cells)[:2] == (21, 30)
            from .licensing import check_notices

            check_notices()
            from .engine import extract
            from .readers import render_pdf

            report = exchange.report("overall", window.cells, window.docs)
            for ext in ("xlsx", "pdf", "csv", "docx", "json"):
                path = Path(test) / ("export." + ext)
                exchange.export(path, *report)
                ok &= path.stat().st_size > 0
                if ext == "pdf":
                    ok &= render_pdf(path)[1] > 0
                if ext in ("xlsx", "docx"):
                    ok &= bool(extract(path).get("text"))
            backup = Path(test) / "test.dcbackup"
            s.backup(backup, "synthetic test")
            s.restore(backup, "synthetic test")
            ok &= totals(s.snapshot()[0]) == (21, 30, 70)
            bundled_ocr = sys.platform == "win32" and getattr(sys, "frozen", False)
            if bundled_ocr:
                import tesserocr

                with tesserocr.PyTessBaseAPI(path=str(ROOT / "tessdata"), lang="rus+kaz+eng") as api:
                    ok &= set(api.GetLoadedLanguages()) >= {"rus", "kaz", "eng"}
            if bundled_ocr or "--external-ocr" in sys.argv:
                from PIL import Image, ImageDraw, ImageFont

                im = Image.new("RGB", (1200, 400), "white")
                font = ImageFont.truetype(str(ROOT / "assets/fonts/NotoSans-Regular.ttf"), 68)
                ImageDraw.Draw(im).multiline_text(
                    (30, 30), "Alpha bank statement\nNovember 2026", font=font, fill="black"
                )
                im.save(Path(test) / "scan.png")
                ok &= "bank" in extract(Path(test) / "scan.png", True, "eng")["text"].lower()
            window.close()
            return 0 if ok else 1
    base = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    if getattr(sys, "frozen", False) and (Path(sys.executable).parent / "portable.flag").is_file():
        base = Path(sys.executable).parent / "data"

    def startup_error(key):
        language = QLocale.system().name().split("_")[0]
        words = catalogue(language if language in LANGS else "en")
        QMessageBox.warning(None, "DocCheck", words[key])
        return 1

    try:
        base.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(base / "session.lock"))
        if not lock.tryLock(100):
            reason = "session_locked" if lock.error() == QLockFile.LockFailedError else "access"
            return startup_error(reason)
        s = Store(base / "projects.sqlite")
        w = Window(s)
    except (OSError, sqlite3.DatabaseError, ValueError, TypeError, KeyError) as exc:
        return startup_error("version" if str(exc) == "version" else "store_error")
    sys.excepthook = lambda tp, e, tb: w.fail(e)
    w.show()
    return app.exec()
