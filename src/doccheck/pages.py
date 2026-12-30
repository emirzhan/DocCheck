# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QCheckBox, QFileDialog, QInputDialog, QLineEdit, QPlainTextEdit

from . import BUILD_VERSION, LICENSE_NAME, exchange, extras
from .licensing import library_credit
from .store import ORG, RULE, presets, totals, validate
from .widgets import COLORS, LANGS, Grid, box, btn, combo, label, panel, scroll, spin


class Pages:
    def table(self, headers, rows, action=None, freeze=False):
        if not rows:
            note = label(self.t("empty_hint"), "sub")
            note.setAlignment(Qt.AlignCenter)
            note.setMinimumHeight(70)
            self.body.addWidget(note)
        widths = self.store.get("widths:" + self.page, {})
        g = Grid(headers, rows, action, freeze, widths)
        key = "widths:" + self.page

        def resize(i, old, width):
            if width >= 48 and i < len(headers) - 1:
                widths[str(i)] = width
                self.store.set(key, widths)

        g.horizontalHeader().sectionResized.connect(resize)
        self.grid = g
        self.body.addWidget(g, 1)
        return g

    def selected(self, rows):
        pick = [rows[i] for i in self.grid.selected()]
        if not pick:
            raise ValueError("select")
        return pick

    def filter_menu(self, items):
        c = combo({None: self.t("all"), **items}, self.filter_by)
        c.setAccessibleName(self.t("filter"))
        c.setMaximumWidth(230)

        def chosen():
            self.filter_by = c.currentData()
            self.draw()

        c.activated.connect(chosen)
        self.tools(c)

    def tag(self, d):
        st = d["status"]
        flags = d.get("flags", [])
        dup = next((k for k in ("duplicate", "possible") if k in flags), None)
        return ("  ·  ".join(self.t(k) for k in dict.fromkeys([st, *([dup] if dup else [])])), dup or st)

    @staticmethod
    def in_queue(d):
        return d["status"] in ("unknown", "review", "wrong_period", "wrong_org") or (
            "possible" in d["flags"] and d["status"] not in ("manual", "rejected")
        )

    @staticmethod
    def is_dup(d):
        return bool({"duplicate", "possible"}.intersection(d["flags"]))

    def show_org(self):
        self.catalog("org")

    def show_rule(self):
        self.catalog("rule")

    def catalog(self, kind):
        t = self.t
        org = kind == "org"
        fields = ORG if org else RULE
        archived = self.filter_by == "archived"
        rows = [
            x
            for x in self.store.items(kind, True)
            if bool(x.get("archived")) == archived and self.matches(*x.values())
        ]
        columns = (
            ["name", "bin", "group", "owner", "contact", "email"]
            if org
            else ["name", "category", "required", "frequency", "deadline", "owner"]
        )

        def archive():
            changes = [dict(x, archived=not archived) for x in self.selected(rows)]
            if self.confirm(t("confirm_change")):
                self.store.save(kind, changes)
                self.refresh()
                self.info(t("run_again"))

        def bulk():
            items = self.selected(rows)
            choices = ["group", "owner", "country"] if org else ["category", "owner", "deadline"]
            d = self.dialog("edit")
            keys = combo({k: t(k) for k in choices})
            val = QLineEdit()

            def save():
                if self.confirm(t("confirm_change")):
                    self.store.save(kind, [{**x, keys.currentData(): val.text()} for x in items])
                    d.accept()
                    self.refresh()

            d.layout().addWidget(box(keys, val, self.button("ok", save, True)))
            d.exec()

        def edit():
            selected = self.selected(rows)
            if len(selected) > 1:
                bulk()
            else:
                self.edit(kind, selected[0])

        def export():
            self.export_table(
                t(kind), [t(k) for k in fields], [[x.get(k, "") for k in fields] for x in rows]
            )

        self.tools(
            self.button("restore" if archived else "archive", archive),
            self.button("edit", edit),
            self.button("import", lambda: self.importer(kind)),
            self.button("export", export),
            self.button("add", lambda: self.edit(kind), True),
        )
        controls = [
            self.button(
                "all" if archived else "archived",
                lambda: self.go(kind, filter_by=None if archived else "archived"),
            )
        ]
        if not org:
            controls.append(self.button("template", lambda: self.go("template")))
        self.body.addWidget(box(*controls, None, label(t("select") + "  ·  Ctrl / Shift", "sub")))

        def display(o, k):
            if k == "required":
                return "✓" if o[k] else "—"
            if k == "frequency":
                return t(o[k])
            return o[k]

        self.table(
            [t(k) for k in columns],
            [[display(x, k) for k in columns] for x in rows],
            lambda i, j: self.edit(kind, rows[i]),
        )

    def show_template(self):
        t = self.t
        rows = [
            x
            for x in presets(self.lang) + self.store.items("template")
            if self.matches(x["name"], *(r["name"] for r in x["rules"]))
        ]

        def apply(x):
            if self.confirm(t("add_template") + " · " + x["name"] + "?"):
                existing = {r["name"].casefold() for r in self.store.items("rule", True)}
                self.store.save(
                    "rule",
                    [validate("rule", r) for r in x["rules"] if r["name"].casefold() not in existing],
                )
                self.refresh()
                self.go("rule")

        def save(rules):
            name, ok = QInputDialog.getText(self, t("template"), t("name"))
            if ok:
                self.store.save("template", [dict(name=name, rules=rules)])
                self.refresh()

        def load():
            path = QFileDialog.getOpenFileName(self, t("import"), "", "JSON (*.json)")[0]
            if not path:
                return
            if Path(path).stat().st_size > 2000000:
                raise ValueError("oversized")
            item = validate("template", json.loads(Path(path).read_text(encoding="utf8")))
            self.store.save("template", [item])
            self.refresh()

        def export():
            item = self.selected(rows)[0]
            path = QFileDialog.getSaveFileName(self, t("export"), "template.json", "JSON (*.json)")[0]
            if path:
                Path(path).write_text(
                    json.dumps(validate("template", item), ensure_ascii=False, indent=2), encoding="utf8"
                )

        self.tools(
            self.button("copy", lambda: save(self.selected(rows)[0]["rules"])),
            self.button("import", load),
            self.button("export", export),
            self.button("add_template", lambda: apply(self.selected(rows)[0]), True),
        )
        self.body.addWidget(
            box(
                (label(t("warning"), "sub", True), 1),
                self.button("save_template", lambda: save(self.rules)),
            )
        )
        self.table(
            [t("name"), t("expected"), t("rule")],
            [[x["name"], len(x["rules"]), ", ".join(r["name"] for r in x["rules"])] for x in rows],
            lambda i, j: apply(rows[i]),
        )

    def pick_files(self):
        paths = QFileDialog.getOpenFileNames(self, self.t("files"))[0]
        self.add_paths(paths)

    def sources(self):
        d = self.dialog("sources", 650, 400)
        paths = self.store.sources()
        g = Grid([self.t("sources")], [[p] for p in paths])

        def remove():
            selected = [paths[i] for i in g.selected()]
            if selected and self.confirm(self.t("confirm_change")):
                self.store.source(selected, True)
                d.accept()
                self.scan()

        d.layout().addWidget(g)
        d.layout().addWidget(box(self.button("remove", remove), None, self.button("close", d.accept)))
        d.exec()

    def files_page(self):
        t = self.t
        mode = self.page
        self.filter_menu({s: t(s) for s in COLORS if s not in ("na", "pending", "missing")})
        if mode == "documents":
            self.tools(
                self.button("sources", self.sources),
                self.button("folders", self.add_folder),
                self.button("files", self.pick_files, True),
            )
            self.body.addWidget(
                box(
                    (label(t("drop"), "sub", True), 1),
                    self.button("full", lambda: self.scan(True)),
                    self.button("sort_files", self.sort_files),
                )
            )

        def show(d):
            if mode == "review" and not self.in_queue(d):
                return False
            if mode == "duplicates" and not self.is_dup(d):
                return False
            if mode == "expiry" and not d.get("expires"):
                return False
            if self.filter_by and self.filter_by not in [d["status"], *d["flags"]]:
                return False
            return self.matches(d["path"], d["organization"], d["name"], t(d["status"]), d["detected"])

        rows = [x for x in self.docs if show(x)]
        self.tools(self.button("preview", lambda: self.preview(self.selected(rows)[0])))
        cols = ["file", "status", "organization", "type", "period", "score", "expires", "error"]
        if mode == "expiry":
            cols = ["file", "expires", "status", "organization", "type"]
        if mode == "duplicates":
            cols = ["file", "status", "original", "organization", "type", "period"]

        def render(x):
            data = dict(
                file=Path(x["path"]).name,
                status=self.tag(x),
                organization=x["organization"],
                type=x["name"],
                period=x.get("detected", ""),
                score=x["score"],
                expires=x.get("expires", ""),
                error=t(x.get("error", "")),
                original=Path(x.get("duplicate_of", "")).name,
            )
            return [data[col] for col in cols]

        self.table([t(k) for k in cols], [render(x) for x in rows], lambda i, j: self.preview(rows[i]))

    def sort_files(self):
        t = self.t
        pid = self.store.pid
        previous = self.copies.get(pid)
        if previous and self.confirm(t("undo") + "?"):

            def undone(result):
                self.copies.pop(pid, None)
                self.info(t("undo") + f" · {len(result)} / {len(previous)}")

            self.task(lambda p: extras.undo(previous), undone)
            return
        dest = QFileDialog.getExistingDirectory(self, t("folder"))
        if not dest:
            return
        plan = extras.plan(self.docs, dest)
        d = self.dialog("sort_files", 860, 530)
        d.layout().addWidget(Grid([t("original"), t("copy")], [[src, target] for src, target, sha in plan]))

        def copied(result):
            self.copies[pid] = result
            with self.store.db:
                self.store.log("sort_files", len(result))
            self.info(f"{t('copy')} · {len(result)} / {len(plan)}")

        def apply():
            if self.confirm(t("confirm_change")):
                d.accept()
                self.task(lambda p: extras.copy_files(plan), copied)

        d.layout().addWidget(self.button("copy", apply, True))
        d.exec()

    def show_matrix(self):
        t = self.t
        self.filter_menu(
            {
                k: t(k)
                for k in (
                    "received",
                    "missing",
                    "review",
                    "duplicate",
                    "wrong_period",
                    "expired",
                    "error",
                    "na",
                )
            }
            | {o["id"]: o["name"] for o in self.orgs}
        )
        self.tools(self.button("reports", lambda: self.go("reports")))
        lookup = {(c["org"], c["rule"]): c for c in self.cells}
        groups = []
        rows = []
        for org in self.orgs:
            cells = [lookup[org["id"], r["id"]] for r in self.rules]
            if not self.matches(
                org["name"], org["group"], org["bin"], org["owner"], *(c["name"] for c in cells)
            ):
                continue
            f = self.filter_by
            if isinstance(f, int) and org["id"] != f:
                continue
            if isinstance(f, str) and not any(
                (
                    c["complete"]
                    if f == "received"
                    else c["required"] and not c["complete"]
                    if f == "missing"
                    else f in [c["status"], *c["flags"]]
                )
                for c in cells
            ):
                continue
            a, n, p = totals(cells)
            groups.append(cells)
            rows.append(
                [org["name"], *[self.tag(c) for c in cells], f"{p}%" if n else t("no_requirements")]
            )

        def detail(i, j):
            if 1 <= j <= len(self.rules):
                self.cell_detail(groups[i][j - 1])

        import textwrap

        self.table(
            [
                t("organization"),
                *[textwrap.fill(r["name"], 16, max_lines=3, placeholder="…") for r in self.rules],
                t("complete"),
            ],
            rows,
            detail,
            True,
        )

    def show_missing(self):
        t = self.t
        rows = [
            c
            for c in self.cells
            if c["required"]
            and not c["complete"]
            and self.matches(c["organization"], c["name"], c["owner"])
        ]
        self.tools(self.button("reminders", lambda: self.go("reminders"), True))
        self.table(
            [t(k) for k in ("organization", "type", "status", "count", "expected", "deadline", "owner")],
            [
                [
                    c["organization"],
                    c["name"],
                    self.tag(c),
                    c["count"],
                    c["minimum"],
                    c["deadline"],
                    c["owner"],
                ]
                for c in rows
            ],
            lambda i, j: self.cell_detail(rows[i]),
        )

    def show_reminders(self):
        t = self.t
        key = "message:" + self.lang
        state = self.page_state
        if key not in state:
            state[key] = self.store.get(key, exchange.TEMPLATES[self.lang])
        field = QPlainTextEdit(state[key])
        field.setAccessibleName(t("message"))
        field.setMaximumHeight(165)

        def remember():
            state[key] = field.toPlainText()

        field.textChanged.connect(remember)

        def save():
            pattern = field.toPlainText()
            exchange.validate_template(pattern, self.lang)
            self.store.set(key, pattern)
            self.info(t("saved"))
            return pattern

        self.body.addWidget(
            panel(
                box(label(t("message"), "heading"), None, self.button("ok", save)),
                field,
                label("  ".join("{" + k + "}" for k in exchange.REMINDER_FIELDS), "sub"),
            )
        )
        outstanding = {}
        for c in self.cells:
            if c["required"] and not c["complete"]:
                outstanding[c["org"]] = outstanding.get(c["org"], 0) + 1
        rows = [o for o in self.orgs if outstanding.get(o["id"]) and self.matches(*o.values())]

        def draft(org):
            # A pending search can replace the editor while the draft dialog is open.
            pattern = save()

            def build():
                return exchange.reminder(org, self.store.month, self.store.snapshot()[0], self.lang, pattern)

            subject, body = build()
            if not body:
                raise ValueError("actual")
            with self.store.db:
                self.store.log("draft", str(org["id"]) + " · " + str(outstanding[org["id"]]))
            d = self.dialog("draft", 680, 530)
            text = QPlainTextEdit(body)
            text.setReadOnly(True)

            def act(mode):
                if build() != (subject, body):
                    raise ValueError("actual")
                if mode == "mail":
                    url = QUrl.fromEncoded(exchange.mailto(org["email"], subject, body).encode())
                    if not QDesktopServices.openUrl(url):
                        raise ValueError("failed")
                elif mode == "eml":
                    path = QFileDialog.getSaveFileName(d, t("export"), "DocCheck.eml", "Email (*.eml)")[0]
                    if not path:
                        return
                    exchange.eml(path, org["email"], subject, body)
                else:
                    QApplication.clipboard().setText(body)
                d.accept()
                self.info(t("done"))

            d.layout().addWidget(label(org["email"] + "  ·  " + subject, "heading", True))
            d.layout().addWidget(text)
            d.layout().addWidget(
                box(
                    self.button("copy", lambda: act("copy")),
                    label("WhatsApp / Telegram", "sub"),
                    None,
                    btn("EML", lambda: act("eml")),
                    self.button("mail", lambda: act("mail"), True),
                )
            )
            d.exec()

        self.tools(self.button("draft", lambda: draft(self.selected(rows)[0]), True))
        self.table(
            [t("organization"), t("email"), t("missing")],
            [[o["name"], o["email"], outstanding[o["id"]]] for o in rows],
            lambda i, j: draft(rows[i]),
        )

    def show_reports(self):
        t = self.t
        state = self.page_state
        kind = combo(exchange.REPORTS[self.lang], state.get("kind"))
        kind.setAccessibleName(t("reports"))
        org = combo({None: t("all"), **{o["id"]: o["name"] for o in self.orgs}}, state.get("org"))
        org.setAccessibleName(t("organization"))
        months = [
            m
            for (m,) in self.store.db.execute(
                "SELECT month FROM period WHERE workspace=? ORDER BY month DESC", (self.store.wid,)
            )
        ]
        other = combo({m: m for m in months if m != self.store.month}, state.get("other"))
        other.setAccessibleName(t("period"))
        view = box(vertical=True)

        def calculate():
            k = kind.currentData()
            cells, docs = (
                self.store.snapshot(True)
                if k in ("periods", "trend", "compare")
                else (self.cells, self.docs)
            )
            if k == "individual" and not org.currentData():
                raise ValueError("select")
            if k == "compare" and not other.currentData():
                raise ValueError("new_period")

            def keep(x):
                if k == "compare" and x["period"] not in (self.store.month, other.currentData()):
                    return False
                return (not org.currentData() or x["org"] == org.currentData()) and self.matches(
                    x["organization"], x["name"], x.get("owner", "")
                )

            return exchange.report(k, list(filter(keep, cells)), list(filter(keep, docs)), self.lang)

        def change():
            state.update(kind=kind.currentData(), org=org.currentData(), other=other.currentData())
            other.setVisible(kind.currentData() == "compare")
            while view.layout().count():
                view.layout().takeAt(0).widget().deleteLater()
            try:
                title, headers, rows = calculate()
            except ValueError as e:
                view.layout().addWidget(label(t(str(e)), "sub"))
                return
            view.layout().addWidget(Grid(headers, rows))

        def save():
            self.export_table(*calculate(), subtitle=f"{org.currentText()}   {self.query}")

        self.body.addWidget(box(kind, org, other, None, self.button("export", save, True)))
        self.body.addWidget(view, 1)
        for c in (kind, org, other):
            c.activated.connect(change)
        change()

    def show_history(self):
        self.table(
            [self.t(k) for k in ("date", "action", "details")],
            [[ts, self.t(k), v] for ts, k, v in self.store.history() if self.matches(ts, self.t(k), v)],
        )

    def show_settings(self):
        s = self.store
        t = self.t
        language = combo(LANGS, self.lang)
        dark = QCheckBox(t("dark"))
        dark.setChecked(s.get("dark", False))
        ocr = QCheckBox(t("ocr"))
        ocr.setChecked(s.get("ocr", False))
        ocrlang = combo({k: k for k in ("rus+kaz+eng", "rus", "kaz", "eng")}, s.get("ocr_lang"))
        watch = spin(s.get(f"watch{s.pid}", 0), 0, 1440)
        scale = spin(s.get("scale", 100), 85, 140)
        model = QLineEdit(s.get("model", ""))
        model.setPlaceholderText("Ollama   ·   OLLAMA_NO_CLOUD=1")
        language.setAccessibleName(t("language"))
        ocrlang.setAccessibleName("OCR · " + t("language"))
        watch.setAccessibleName(t("watch"))
        scale.setAccessibleName(t("scale"))
        model.setAccessibleName(t("model"))

        def save():
            for k, v in [
                ("lang", language.currentData()),
                ("dark", dark.isChecked()),
                ("ocr", ocr.isChecked()),
                ("ocr_lang", ocrlang.currentData()),
                (f"watch{s.pid}", watch.value()),
                ("scale", scale.value()),
                ("model", model.text().strip()),
            ]:
                s.set(k, v)
            self.rebuild()
            self.info(self.t("saved"))

        self.body.addWidget(
            scroll(
                box(
                    panel(
                        box(
                            label(t("language")),
                            language,
                            None,
                            dark,
                            None,
                            label(t("scale") + " %"),
                            scale,
                        ),
                        box(ocr, ocrlang, None),
                        box(label(t("watch")), watch, None),
                        box(label(t("model")), model),
                        box(None, self.button("ok", save, True)),
                    ),
                    panel(
                        label(t("backup"), "heading"),
                        label(str(s.path), "sub", True),
                        box(
                            self.button("backup", self.backup),
                            self.button("restore", lambda: self.backup(True)),
                            None,
                        ),
                    ),
                    panel(
                        label(t("about"), "heading"),
                        label(f"DocCheck {BUILD_VERSION}   ·   © 2026 emirzhan"),
                        label(LICENSE_NAME),
                        label(t("license_scope"), "sub", True),
                        label(library_credit(), "sub", True),
                        box(self.button("license", self.show_license), None),
                    ),
                    None,
                    vertical=True,
                )
            )
        )
