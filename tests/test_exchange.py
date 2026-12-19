# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
import csv
import json
import zipfile
from contextlib import closing
from datetime import date
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree

import openpyxl
import pytest

from doccheck import ROOT
from doccheck import exchange as x
from doccheck.store import ORG, RULE, Store


@pytest.fixture
def cells():
    base = dict(
        org=1,
        rule=1,
        organization="Aral",
        name="Act",
        period="2026-11",
        owner="Team",
        status="missing",
        required=True,
        minimum=1,
        count=0,
        deadline="",
        complete=False,
    )
    return [
        base,
        dict(base, rule=2, name="Invoice", complete=True, count=1, status="manual"),
        dict(base, rule=3, name="Offer", required=False, status="na"),
        dict(base, rule=4, name="Report", count=1, minimum=3),
        dict(base, org=2, organization="Delta", name="Contract", required=False),
        dict(base, period="2026-12", status="received", count=1, complete=True),
    ]


def test_excel_sheets_mapping_formulas_reload(tmp_path):
    path = tmp_path / "contacts.xlsx"
    book = openpyxl.Workbook()
    tab = book.create_sheet("Клиенты")
    tab.append(["Данные за ноябрь"])
    tab.append([])
    tab.append(["Имя компании", "БИН / ИИН", "Телефон", "Папка"])
    tab.append(["Компания 1", 1234, "+00 05", r"\\example.invalid\private"])
    tab["B4"].number_format = "000000000000"
    tab.append(["Компания 2", "000000001234"])
    tab.append(["=SUM(1,2)", "000000001235"])
    book.save(path)
    assert x.sheets(path) == ["Sheet", "Клиенты"]
    assert x.read_table(path, "Sheet").rows == []
    table = x.read_table(path, sheet="Клиенты")
    assert table.header == 3 and table.mapping == {"bin": 1, "phone": 2}
    text = "".join(x.spreadsheet_values(path.read_bytes(), "xlsx"))
    assert "000000001234" in text and "SUM" not in text
    mapping = table.mapping | {"name": 0}
    rows, errors = x.mapped(table, mapping)
    assert rows == [{"name": "Компания 1", "bin": "000000001234", "phone": "+00 05"}]
    assert errors == ["Строка 5 · Повтор строки 4", "Строка 6 · Формула или ошибка в ячейке"]
    with closing(Store(tmp_path / "data.sqlite")) as db:
        db.create("Sample", "2026-11")
        db.set("excel", mapping)
        db.save("org", rows, update=True)
        tab["A4"].value = "Компания новая"
        tab["C4"].value = None
        book.save(path)
        updated, _ = x.mapped(x.read_table(path, "Клиенты", 3), db.get("excel"))
        db.save("org", updated, update=True)
        db.save("org", updated, update=True)
        orgs = db.items("org")
        assert len(orgs) == 1
        assert orgs[0]["name"] == "Компания новая" and orgs[0]["phone"] == "+00 05"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1251"])
def test_csv_rules_and_errors(tmp_path, encoding):
    path = tmp_path / "rules.csv"
    path.write_text(
        "Документ;Обязательность;Срок сдачи;Минимум;Периодичность\n"
        "Акт;Да;05.12.2026;2;ежемесячно\n"
        "Справка;0;2026/12/20;1;once\n"
        "Счёт;Да;31.02.2026;1;monthly\n"
        "Лист;yes;01/02/2026;-1;monthly\n"
        ";yes;01/02/2026;1;monthly\n",
        encoding=encoding,
    )
    assert x.sheets(path) == ["CSV"]
    table = x.read_table(path)
    records, errors = x.mapped(table, table.mapping, "en")
    assert len(records) == 2
    assert records[0] == dict(
        name="Акт", required=True, deadline="2026-12-05", minimum=2, maximum=2, frequency="monthly"
    )
    assert records[1]["required"] is False and records[1]["deadline"] == "2026-12-20"
    assert errors == ["Row 4 · Invalid date", "Row 5 · Invalid quantity", "Row 6 · Missing name"]
    assert x.mapped(table, {})[1]
    assert x.mapped(table, {"name": 0, "bin": 0})[1]
    assert x.mapped(table, {"name": -1})[1]
    assert x.mapped(table, {"name": 5})[1]


def test_excel_dates_and_kk_fields(tmp_path):
    book = openpyxl.Workbook()
    book.active.append(["Құжат атауы", "Міндетті", "Тапсыру мерзімі", "Жиілік"])
    book.active.append(["Құжат", "Иә", date(2026, 12, 5), "ай сайын"])
    path = tmp_path / "kk.xlsx"
    book.save(path)
    table = x.read_table(path)
    records, errors = x.mapped(table, table.mapping, "kk")
    assert not errors
    assert records == [
        {"name": "Құжат", "required": True, "deadline": "2026-12-05", "frequency": "monthly"}
    ]


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
@pytest.mark.parametrize("kind,fields", [("org", ORG), ("rule", RULE)])
def test_exported_headers_reimport(lang, kind, fields, tmp_path):
    words = json.loads((ROOT / "locales" / f"{lang}.json").read_text(encoding="utf8"))
    path = tmp_path / f"{lang}.xlsx"
    values = {
        "name": "Арал",
        "bin": "000010",
        "required": False,
        "frequency": "custom",
        "schedule": "2026-03,2026-05",
    }
    x.export(path, words[kind], [words[k] for k in fields], [[values.get(k, "") for k in fields]], lang)
    result = x.read_table(path)
    # Folder mapping always requires deliberate user selection.
    assert result.mapping == {k: i for i, k in enumerate(fields) if k != "folder"}
    rows, errors = x.mapped(result, result.mapping, lang)
    assert not errors and rows == [{k: v for k, v in values.items() if k in fields}]


@pytest.mark.parametrize(
    "filename,data",
    [
        ("bad.xls", b"not-a-sheet"),
        ("bad.xlsx", b"text"),
        ("empty.csv", b""),
        ("unclosed.csv", b'"bad\n'),
        ("wide.csv", b";" * 512),
        ("binary.csv", b"\0"),
    ],
)
def test_invalid_import(tmp_path, filename, data):
    path = tmp_path / filename
    path.write_bytes(data)
    with pytest.raises(ValueError):
        x.read_table(path)


def test_xlsx_rejects_embedded_dtd(tmp_path):
    path = tmp_path / "unsafe.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<a/>")
        archive.writestr("xl/workbook.xml", '<!DOCTYPE a [<!ENTITY x SYSTEM "file:///unsafe">]><a>&x;</a>')
    with pytest.raises(ValueError, match="unsafe"):
        x.sheets(path)


@pytest.mark.parametrize("lang", ["en", "ru", "kk"])
def test_reports(lang, cells):
    files = [
        dict(status="review", flags=["possible", "expired"], period="2026-11", path="a"),
        dict(status="received", flags=["expiring", "duplicate"], period="2026-11", path="b"),
        dict(status="error", flags=[], period="2026-11", error="corrupt", path="c"),
    ]
    assert len(x.REPORTS[lang]) == 12
    for kind, title in x.REPORTS[lang].items():
        data = cells if kind != "individual" else [c for c in cells if c["org"] == 1]
        name, headers, rows = x.report(kind, data, files, lang)
        assert name == title and headers and rows
        assert all(len(row) == len(headers) for row in rows)
        if kind in ("missing", "duplicates"):
            assert len(rows) == 2
        if kind in ("expired", "expiring", "errors"):
            assert len(rows) == 1
        if kind == "periods":
            assert rows == [["2026-11", 3, 1, 2, "33.3%"], ["2026-12", 1, 1, 0, "100.0%"]]
        if kind == "trend":
            assert [row[-2:] for row in rows] == [[2, "—"], [1, "-1"]]
        if kind == "compare":
            assert rows[0] == ["Aral", "33.3%", "100.0%", "+66.7"]
            assert rows[1][1] == x.TEXT[lang]["none"]
    with pytest.raises(ValueError):
        x.report("compare", cells[:1], files, lang)
    with pytest.raises(ValueError):
        x.report("individual", cells, files, lang)


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
def test_new_draft_every_time(cells, lang, tmp_path):
    org = dict(id=1, name="Aral", contact="Test")
    subject, body = x.reminder(org, "2026-11", cells + cells, lang)
    assert "2026-11" in subject and "Aral" in body
    assert body.count("1. Act") == 1 and "2. Report" in body
    assert "Invoice" not in body and "Offer" not in body and "Contract" not in body
    email = "accounts+test@example.invalid"
    parsed = urlparse(x.mailto(email, subject, body))
    assert parsed.scheme == "mailto" and parse_qs(parsed.query) == {"subject": [subject], "body": [body]}
    out = tmp_path / "draft.eml"
    x.eml(out, email, subject, body)
    message = BytesParser(policy=policy.default).parsebytes(out.read_bytes())
    assert message["To"] == email and message["Subject"] == subject
    assert message["X-Unsent"] == "1"
    assert message.get_content().splitlines() == body.splitlines()
    cells[0].update(count=1, complete=True)
    assert x.reminder(org, "2026-11", cells, lang, "{contact}\n{documents}")[1].startswith(
        "Test\n1. Report"
    )
    cells[3].update(count=3, complete=True)
    assert x.reminder(org, "2026-11", cells, lang) == ("", "")


@pytest.mark.parametrize(
    "template",
    [
        "{name.__class__} {documents}",
        "{documents:100000000}",
        "{documents}{documents}",
        "{contact}",
        "{",
    ],
)
def test_bad_template_and_email(cells, template):
    with pytest.raises(ValueError):
        x.reminder({"id": 1}, "2026-11", cells, template=template)
    with pytest.raises(ValueError):
        x.mailto("x@example.invalid?bcc=other@example.invalid", "subject", "body")
    with pytest.raises(ValueError):
        x.mailto("x@example.invalid", "subject\r\nBcc: other@example.invalid", "body")


def test_exports_inert_data_and_metadata(tmp_path):
    values = ["=2+2", "+15", "-1", "@formula", "\tNOW()", " \r=2", '";=SUM(1;2)', "A&B <Кесте>"]
    headers = ["Organization", "BIN"]
    rows = [[v, "000012"] for v in values]
    for suffix in ("xlsx", "csv", "docx", "json"):
        path = tmp_path / f"out.{suffix}"
        x.export(path, "Summary", headers, rows, "en", "2026-11")
        if suffix == "xlsx":
            wb = openpyxl.load_workbook(path, read_only=True)
            data = list(wb.active.rows)
            assert data[0][0].value == "Summary" and "2026-11" in data[1][0].value
            assert all(row[0].data_type == "s" and row[1].value == "000012" for row in data[4:])
            # XML readers may normalize a literal CR to LF.
            assert [row[0].value.replace("\r", "\n") for row in data[4:]] == [
                value.replace("\r", "\n") for value in values
            ]
            wb.close()
        if suffix == "csv":
            with path.open(encoding="utf-8-sig", newline="") as source:
                data = list(csv.reader(source, delimiter=";"))
            assert all(row[0].startswith("'") and row[1] == "000012" for row in data[1:7])
            assert data[-1] == rows[-1]
        if suffix == "docx":
            with zipfile.ZipFile(path) as package:
                xml = ElementTree.fromstring(package.read("word/document.xml"))
                assert "A&B <Кесте>" in "".join(xml.itertext()) and len(xml.findall(".//{*}tr")) == 9
                assert not xml.findall(".//{*}fldSimple")
        if suffix == "json":
            result = json.loads(path.read_text(encoding="utf-8"))
            assert result["rows"] == rows and result["filters"] == "2026-11"


def test_pdf_repeated_header_and_unicode(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    import pypdfium2
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    assert app
    path = tmp_path / "review.pdf"
    rows = [[f"Тест {i}", "Үлгі"] for i in range(60)] + [["End", "word " * 800 + "finished"]]
    x.export(path, "Сводка", ["Номер", "Атауы"], rows)
    with pypdfium2.PdfDocument(path) as document:
        assert len(document) >= 3
        text = [page.get_textpage().get_text_bounded() for page in document]
        assert all("Сводка" in page and "Атауы" in page for page in text), [repr(p[:120]) for p in text]
        assert "Үлгі" in text[0] and "finished" in text[-1]


def test_export_preserves_previous_file_on_failure(tmp_path):
    path = tmp_path / "report.json"
    path.write_bytes(b"original")
    with pytest.raises(ValueError):
        x.export(path, "Report", ["Number"], [[float("nan")]])
    assert path.read_bytes() == b"original" and len(list(tmp_path.iterdir())) == 1
