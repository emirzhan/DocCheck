# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pyzipper
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import LICENSE_NAME, exchange
from .engine import extract, render_pdf, safe_bytes
from .licensing import documents
from .store import DEFAULT, FREQ, ORG, RULE
from .widgets import Grid, box, btn, combo, icon, label, scroll, spin


class Dialog(QDialog):
    def exec(self):
        # Release previews and their signal handlers after the nested event loop exits.
        try:
            return super().exec()
        finally:
            self.deleteLater()


class Forms:
    def show_license(self):
        window = self.dialog("license", 660, 540)
        files = documents(self.lang, self.t)
        selection = combo({path: title for title, path in files})
        selection.setAccessibleName(self.t("license"))
        text = QPlainTextEdit()
        text.setReadOnly(True)

        def display(index):
            text.setAccessibleName(files[index][0])
            text.setPlainText(files[index][1].read_text(encoding="utf-8-sig"))

        display(0)
        selection.currentIndexChanged.connect(display)
        window.layout().addWidget(label(LICENSE_NAME, "heading"))
        window.layout().addWidget(selection)
        window.layout().addWidget(text, 1)
        window.layout().addWidget(box(None, self.button("close", window.accept)))
        window.exec()

    def dialog(self, key, w=470, h=None):
        d = Dialog(self)
        d.setWindowTitle("DocCheck · " + self.t(key))
        layout = QVBoxLayout(d)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        d.setMinimumWidth(w)
        if h:
            d.resize(w, h)
        return d

    def edit(self, kind, row=None):
        row = row or {}
        t = self.t
        fields = ORG if kind == "org" else RULE
        d = self.dialog(kind, 595, 660)
        widgets = {}
        w = QWidget()
        form = QFormLayout(w)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(9)
        for key in fields:
            value = row.get(key, DEFAULT.get(key, ""))
            if key == "frequency":
                field = combo({k: t(k) for k in FREQ}, value)
            elif key == "required":
                field = QCheckBox()
                field.setChecked(value)
            elif key in ("minimum", "maximum", "validity"):
                field = spin(value, 0 if key == "validity" else 1)
            elif key in ("extra", "comment"):
                field = QPlainTextEdit(value)
                field.setMaximumHeight(75)
            else:
                field = QLineEdit(value)
                if key == "folder":

                    def browse():
                        path = QFileDialog.getExistingDirectory(d, t("folder"))
                        if path:
                            widgets["folder"].setText(path)

                    action = field.addAction(icon("documents", "#309276"), QLineEdit.TrailingPosition)
                    action.setText(t("folder"))
                    action.triggered.connect(browse)
                field.setPlaceholderText(
                    {
                        "formats": "pdf, docx, xlsx",
                        "aliases": "A, B",
                        "keywords": "A, B",
                        "deadline": t("date_format"),
                        "schedule": "2026-11, 2026-12",
                    }.get(key, "")
                )
            field.setAccessibleName(t(key))
            widgets[key] = field
            form.addRow(t(key) + (" *" if key == "name" else ""), field)
        d.layout().addWidget(scroll(w))

        def save():
            out = row.copy()
            for key, f in widgets.items():
                if isinstance(f, QSpinBox):
                    out[key] = f.value()
                elif isinstance(f, QCheckBox):
                    out[key] = f.isChecked()
                elif isinstance(f, QPlainTextEdit):
                    out[key] = f.toPlainText()
                elif isinstance(f, QComboBox):
                    out[key] = f.currentData()
                else:
                    out[key] = f.text().strip()
            self.store.save(kind, [out])
            d.accept()
            self.refresh()
            self.info(t("run_again"))

        d.layout().addWidget(box(None, self.button("stop", d.reject), self.button("ok", save, True)))
        d.exec()

    def importer(self, kind):
        t = self.t
        path = QFileDialog.getOpenFileName(self, t("import"), "", "Excel / CSV (*.xlsx *.xls *.csv)")[0]
        if not path:
            return

        def begin(progress):
            sheets = exchange.sheets(path)
            return sheets, exchange.read_table(path, sheets[0])

        self.task(begin, lambda result: self.mapping(kind, path, *result))

    def mapping(self, kind, path, sheets, table):
        t = self.t
        d = self.dialog("import", 835, 650)
        sheet = combo({s: s for s in sheets})
        sheet.setAccessibleName(t("sheet"))
        loaded_sheet = sheet.currentData()
        header = spin(table.header, 1, 1048576)
        header.setAccessibleName(t("header"))
        fields = ORG if kind == "org" else RULE
        content = box(vertical=True)
        check = QCheckBox(t("update"))
        widgets = {}

        def render():
            widgets.clear()
            while content.layout().count():
                content.layout().takeAt(0).widget().deleteLater()
            grid = Grid(table.headers, table.rows[:8])
            content.layout().addWidget(grid, 2)
            w = QWidget()
            f = QGridLayout(w)
            key = "mapping:" + kind + json.dumps(table.headers)
            saved = self.store.get(key, table.mapping)
            for j, k in enumerate(fields):
                c = combo({-1: "—", **{i: s for i, s in enumerate(table.headers)}}, saved.get(k, -1))
                c.setAccessibleName(t(k))
                c.setMaximumWidth(205)
                widgets[k] = c
                f.addWidget(label(t(k)), j // 2, j % 2 * 2)
                f.addWidget(c, j // 2, j % 2 * 2 + 1)
            content.layout().addWidget(scroll(w), 3)

        def reload_table(auto=False):
            nonlocal table, loaded_sheet
            table = exchange.read_table(path, sheet.currentData(), None if auto else header.value())
            loaded_sheet = sheet.currentData()
            header.setValue(table.header)
            render()

        def save():
            # Never import rows from an older preview if the controls have changed.
            if sheet.currentData() != loaded_sheet or header.value() != table.header:
                reload_table()
                return
            mapping = {k: w.currentData() for k, w in widgets.items() if w.currentData() >= 0}
            rows, errors = exchange.mapped(table, mapping, self.lang)
            if errors:
                QMessageBox.warning(d, t("import"), "\n".join(errors[:12]))
                return
            if not rows:
                raise ValueError("empty")
            if not self.confirm(
                f"{t('import')} · {len(rows)}\n"
                + (
                    t("folder") + " · " + str(sum(bool(x.get("folder")) for x in rows)) + "\n"
                    if "folder" in mapping
                    else ""
                )
                + t("confirm_change")
            ):
                return
            self.store.save(kind, rows, check.isChecked())
            self.store.set("mapping:" + kind + json.dumps(table.headers), mapping)
            d.accept()
            self.refresh()
            self.info(t("saved") + f" · {len(rows)}")

        sheet.activated.connect(lambda: reload_table(True))
        d.layout().addWidget(
            box(label(t("sheet")), sheet, label(t("header")), header, self.button("preview", reload_table))
        )
        d.layout().addWidget(content, 1)
        d.layout().addWidget(
            box(check, None, self.button("stop", d.reject), self.button("import", save, True))
        )
        render()
        d.exec()

    def export_table(self, title, headers, rows, subtitle=""):
        path, filter_name = QFileDialog.getSaveFileName(
            self,
            self.t("export"),
            "DocCheck",
            "Excel (*.xlsx);;PDF (*.pdf);;CSV (*.csv);;Word (*.docx);;JSON (*.json)",
        )
        if not path:
            return
        if not Path(path).suffix:
            path += filter_name.split("*")[-1].rstrip(")")
        self.task(
            lambda p: exchange.export(path, title, headers, rows, self.lang, subtitle),
            lambda _: self.info(self.t("saved") + " · " + path),
        )

    def backup(self, restore=False):
        t = self.t
        path = (QFileDialog.getOpenFileName if restore else QFileDialog.getSaveFileName)(
            self, t("backup"), "" if restore else "DocCheck.dcbackup", "DocCheck (*.dcbackup)"
        )[0]
        if not path:
            return
        password, ok = QInputDialog.getText(self, t("backup"), t("password"), QLineEdit.Password)
        if not ok:
            return
        if restore:
            if not self.confirm(t("replace")):
                return
            safe = self.store.path.with_name(
                "before-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".dcbackup"
            )
            self.store.backup(safe)
            try:
                self.store.restore(path, password)
            except (pyzipper.BadZipFile, RuntimeError, sqlite3.DatabaseError) as exc:
                raise ValueError("bad_backup") from exc
            except ValueError as exc:
                key = {"schema": "version", "size": "oversized"}.get(str(exc))
                if key:
                    raise ValueError(key) from exc
                raise
            self.copies.clear()
            self.page = "home"
            self.rebuild()
            self.info(t("backup") + " · " + str(safe))
        else:
            if not Path(path).suffix:
                path += ".dcbackup"
            self.store.backup(path, password)
            self.info(t("saved"))

    def cell_detail(self, c):
        t = self.t
        records = [x for x in self.docs if x["org"] == c["org"] and x["rule"] == c["rule"]]
        d = self.dialog("details", 765, 395)
        d.layout().addWidget(label(c["organization"] + "   /   " + c["name"], "heading", True))
        d.layout().addWidget(
            label(f"{t(c['status'])}   ·   {c['count']} / {c['minimum']}   ·   {c['deadline']}")
        )
        if records:
            d.layout().addWidget(
                Grid(
                    [t("file"), t("status"), t("period")],
                    [[Path(x["path"]).name, self.tag(x), x["detected"]] for x in records],
                    lambda i, j: (d.accept(), self.preview(records[i])),
                )
            )
        else:
            d.layout().addWidget(label(t("no_sources"), "sub"))
            d.layout().addWidget(self.button("files", lambda: (d.accept(), self.pick_files()), True))
        d.layout().addWidget(self.button("close", d.accept))
        d.exec()

    def preview(self, doc):
        ocr = self.store.get("ocr", False)
        lang = self.store.get("ocr_lang", "rus+kaz+eng")
        self.task(lambda p: extract(doc["path"], ocr=ocr, lang=lang), lambda data: self.detail(doc, data))

    def detail(self, doc, data):
        from io import BytesIO

        from PIL import Image

        from .extras import analyze

        t = self.t
        path = doc["path"]
        d = self.dialog("preview", 900, 690)
        d.layout().addWidget(label(Path(path).name, "heading", True))
        loc = label(path, "sub", True)
        loc.setTextInteractionFlags(Qt.TextSelectableByMouse)
        d.layout().addWidget(loc)
        info = [
            t(a) for a in dict.fromkeys([doc["status"], *doc["flags"], *doc["reasons"], doc["error"]]) if a
        ]
        d.layout().addWidget(
            label(
                f"{t('score')}  {doc['score']} / 100   ·   {doc['detected'] or '—'}   ·   "
                + "  /  ".join(info),
                "",
                True,
            )
        )
        if doc.get("duplicate_of"):
            d.layout().addWidget(label(t("original") + "   " + doc["duplicate_of"], "sub", True))
        tabs = QTabWidget()
        text = data.get("text", "")
        content = QPlainTextEdit(text or t(data.get("error") or "no_text"))
        content.setReadOnly(True)
        search = QLineEdit()
        search.setAccessibleName(t("search"))
        search.setPlaceholderText(t("search"))

        def find():
            if not content.find(search.text()):
                content.moveCursor(QTextCursor.Start)
                content.find(search.text())

        search.returnPressed.connect(find)
        tabs.addTab(
            box(
                box(
                    search, self.button("search", find), btn("−", content.zoomOut), btn("+", content.zoomIn)
                ),
                content,
                vertical=True,
            ),
            t("text"),
        )
        if doc["name"]:
            search.setText(doc["name"])
            find()
        valid = bool(data.get("sha") and data["sha"] == doc.get("sha") and not data.get("error"))
        if not valid:
            d.layout().addWidget(label(t("run_again"), "sub"))
        ext = Path(path).suffix.lower()
        if valid and ext in (".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".tif", ".webp"):
            view = label("")
            view.setAlignment(Qt.AlignCenter)
            page = spin(1, 1, 1)
            zoom = spin(100, 25, 300)
            page.setAccessibleName(t("page"))
            zoom.setAccessibleName(t("scale"))
            zoom.setSingleStep(25)
            area = QScrollArea()
            area.setWidget(view)

            def show():
                if ext == ".pdf":
                    im, n = render_pdf(path, page.value() - 1, 1.2)
                    page.setMaximum(n)
                else:
                    im = Image.open(BytesIO(safe_bytes(path)))
                    page.setMaximum(getattr(im, "n_frames", 1))
                    im.seek(page.value() - 1)
                    if im.width * im.height > 24000000:
                        raise ValueError("oversized")
                im = im.convert("RGB")
                pix = QPixmap.fromImage(
                    QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format_RGB888)
                )
                view.setPixmap(
                    pix.scaled(
                        min(4000, int(770 * zoom.value() / 100)),
                        4000,
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation,
                    )
                )
                view.adjustSize()

            page.valueChanged.connect(show)
            zoom.valueChanged.connect(show)
            show()
            tabs.addTab(
                box(box(label(t("page")), page, None, label(t("scale") + " %"), zoom), area, vertical=True),
                t("preview"),
            )
            tabs.setCurrentIndex(1)
        if valid and ext in (".csv", ".xlsx", ".xls"):
            try:
                table = exchange.read_table(path)
                tabs.addTab(Grid(table.headers, table.rows), t("sheet"))
            except ValueError:
                pass
        d.layout().addWidget(tabs, 1)
        org = combo({None: "—", **{x["id"]: x["name"] for x in self.orgs}}, doc["org"])
        rule = combo({None: "—", **{x["id"]: x["name"] for x in self.rules}}, doc["rule"])
        org.setAccessibleName(t("organization"))
        rule.setAccessibleName(t("type"))
        d.layout().addWidget(box(label(t("organization")), (org, 1), label(t("type")), (rule, 1)))

        def decision(accept):
            if accept and not self.confirm(t("confirm_change")):
                return
            self.store.decide(path, org.currentData(), rule.currentData(), accept)
            d.accept()
            self.refresh()

        def ai():
            model = self.store.get("model", "")
            if not self.confirm(t("ai_warn") + "\nOLLAMA_NO_CLOUD=1 · " + model):
                return
            d.accept()

            def result(value):
                q = self.dialog("ai", 620, 440)
                field = QPlainTextEdit(value)
                field.setReadOnly(True)
                q.layout().addWidget(field)
                q.exec()

            self.task(lambda p: analyze(text, model, self.lang), result)

        confirm = self.button("confirm", lambda: decision(True), True)
        confirm.setEnabled(valid)
        llm = self.button("ai", ai)
        llm.setVisible(bool(text and self.store.get("model")))
        d.layout().addWidget(
            box(
                llm,
                None,
                self.button("close", d.reject),
                self.button("reject", lambda: decision(False)),
                confirm,
            )
        )
        d.exec()
