# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Exercise the five-file accounting example offline with real PDF, XML and XLSX readers."""

import socket

import openpyxl
from PySide6.QtGui import QFont, QPainter, QPdfWriter

from doccheck import ROOT, exchange
from doccheck.app import bootstrap
from doccheck.store import Store, presets, totals


def test_mixed_accounting_bundle_without_network(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = bootstrap()
    assert app
    from PySide6.QtGui import QFontDatabase

    QFontDatabase.addApplicationFont(str(ROOT / "assets/fonts/NotoSans-Regular.ttf"))

    def blocked(*args, **kwargs):
        raise AssertionError("Unexpected network call")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    db = Store(tmp_path / "demo.sqlite")
    db.create("Demo", "2026-11")
    db.save("org", [{"name": "ТОО «Альфа»", "short": "Альфа"}])
    db.save("rule", presets("ru")[0]["rules"])
    directory = tmp_path / "sample"
    directory.mkdir()

    def make_pdf(name, document):
        path = directory / name
        writer = QPdfWriter(str(path))
        writer.setResolution(96)
        painter = QPainter(writer)
        painter.setFont(QFont("Noto Sans", 14))
        painter.drawText(35, 65, f"Альфа   {document}   2026-11")
        painter.end()
        return path

    make_pdf("выписка_ноябрь.pdf", "Банковская выписка")
    act = make_pdf("акт_выполненных_работ.pdf", "Акт выполненных работ")
    (directory / "акт_выполненных_работ_копия.pdf").write_bytes(act.read_bytes())
    (directory / "ЭСФ_2026_11.xml").write_text("<invoice>Альфа ЭСФ 2026-11</invoice>", encoding="utf8")
    wb = openpyxl.Workbook()
    wb.active.append(["Альфа", "Товарная накладная", "2026-10"])
    wb.save(directory / "накладная_октябрь.xlsx")
    db.source([directory])
    assert db.scan() == (5, 5)
    cells, docs = db.snapshot()
    assert totals(cells) == (3, 5, 60)
    assert [c["status"] for c in cells] == ["received"] * 3 + ["wrong_period", "missing"]
    assert sum("duplicate" in d["flags"] for d in docs) == 1
    org = db.items("org")[0]
    subject, body = exchange.reminder(org, db.month, cells)
    assert cells[3]["name"] in body and cells[4]["name"] in body and cells[2]["name"] not in body
    exchange.eml(tmp_path / "draft.eml", "example@example.invalid", subject, body)
    exchange.export(tmp_path / "summary.xlsx", *exchange.report("overall", cells, docs))
    assert db.scan() == (5, 0)
    db.close()
