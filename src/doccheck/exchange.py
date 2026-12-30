# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Import mappings, localized reports and offline, unsent messages."""

import csv
import io
import json
import os
import re
import tempfile
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from email import policy
from email.message import EmailMessage
from pathlib import Path
from string import Formatter
from urllib.parse import quote, urlencode

from .exchange_i18n import FREQUENCIES, HEADERS, REPORTS, TEMPLATES, TEXT
from .readers import safe_bytes, validate_office


@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]
    header: int
    mapping: dict[str, int]


def _key(value):
    return re.sub(r"[\W_]", "", value.casefold())


def _aliases(data):
    return {_key(alias): field for field, names in data.items() for alias in (*names, field)}


_HEADERS = _aliases(HEADERS)
_FREQUENCIES = _aliases(FREQUENCIES)
_BAD = "⚠ #CELL!"
_MAX_ROWS = 1_048_576
_MAX_COLUMNS = 512
_MAX_CELLS = 2_000_000


def _display(value, pattern=""):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if type(value) is int and re.fullmatch("0{2,64}", pattern):
        return str(value).zfill(len(pattern))
    return "" if value is None else str(value).strip()


def _rows_xls(book, sheet):
    import xlrd

    tab = book.sheet_by_name(sheet)
    if tab.nrows * tab.ncols > _MAX_CELLS:
        raise ValueError("oversized")
    for i in range(tab.nrows):
        row = []
        for cell in tab.row(i):
            if cell.ctype == xlrd.XL_CELL_ERROR:
                row.append(_BAD)
                continue
            val = cell.value
            if cell.ctype == xlrd.XL_CELL_DATE:
                val = xlrd.xldate_as_datetime(val, book.datemode)
            fmt = book.format_map.get(book.xf_list[cell.xf_index].format_key)
            row.append(_display(val, fmt.format_str if fmt else ""))
        yield row


def _rows_xlsx(book, sheet):
    tab = book[sheet]
    tab.reset_dimensions()  # Ignore stale worksheet extents from spreadsheet editors.
    for cells in tab.iter_rows():
        yield [
            _BAD if c.data_type in ("e", "f") else _display(c.value, c.number_format or "") for c in cells
        ]


def _rows_csv(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1251")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        raise ValueError("corrupt")
    sample = text[:8192]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=";,\t|").delimiter
    except csv.Error:
        delimiter = max(";,\t|", key=sample.count)
    for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True):
        yield [cell.strip() for cell in row]


def _check_xlsx(data):
    from defusedxml.common import DefusedXmlException
    from defusedxml.ElementTree import iterparse

    validate_office(data, "xlsx")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                if name.lower().endswith((".xml", ".rels")):
                    with archive.open(name) as source:
                        for _, node in iterparse(source, forbid_dtd=True):
                            if node.tag.endswith("}row") and "r" in node.attrib:
                                index = node.attrib["r"]
                                if (
                                    not re.fullmatch("[0-9]{1,7}", index)
                                    or not 1 <= int(index) <= _MAX_ROWS
                                ):
                                    raise ValueError("oversized")
                            if node.tag.endswith("}c") and "r" in node.attrib:
                                if not re.fullmatch("[A-Za-z]{1,3}[0-9]{1,7}", node.attrib["r"]):
                                    raise ValueError("corrupt")
                            node.clear()
    except DefusedXmlException:
        raise ValueError("unsafe") from None


@contextmanager
def _workbook(data, kind):
    if kind == "csv":
        yield ["CSV"], lambda _: _rows_csv(data)
    elif kind == "xlsx":
        import openpyxl

        _check_xlsx(data)
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        try:
            yield [tab.title for tab in book.worksheets], lambda key: _rows_xlsx(book, key)
        finally:
            book.close()
    elif kind == "xls":
        import xlrd

        if not data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
            raise ValueError("corrupt")
        try:
            with xlrd.open_workbook(
                file_contents=data,
                on_demand=True,
                formatting_info=True,
                ragged_rows=True,
                logfile=io.StringIO(),
            ) as book:
                yield book.sheet_names(), lambda key: _rows_xls(book, key)
        except xlrd.XLRDError as exc:
            raise ValueError("protected" if "encrypt" in str(exc).lower() else "corrupt") from None
    else:
        raise ValueError("unsupported")


def _book(path):
    return _workbook(safe_bytes(path), Path(path).suffix.lower()[1:])


def _bounded_rows(rows):
    width = chars = 0
    for number, row in enumerate(rows, 1):
        width = max(width, len(row), 1)
        chars += sum(map(len, row))
        if (
            number > _MAX_ROWS
            or width > _MAX_COLUMNS
            or number * width > _MAX_CELLS
            or chars > 32 * 1024**2
        ):
            raise ValueError("oversized")
        yield row


def spreadsheet_values(data: bytes, kind: str):
    """Yield visible values for classification using the same safety checks as import."""
    with _import_errors(), _workbook(data, kind) as (names, read):
        for name in names:
            for row in _bounded_rows(read(name)):
                yield "\t".join("" if cell == _BAD else cell for cell in row)
                yield "\n"


@contextmanager
def _import_errors():
    """Parser errors can include document values. Pass only reason codes to callers."""
    try:
        yield
    except Exception as exc:
        if isinstance(exc, ValueError) and str(exc) in TEXT["en"]:
            raise
        raise ValueError("corrupt") from None


def sheets(path) -> list[str]:
    with _import_errors(), _book(path) as (names, _):
        if not names:
            raise ValueError("empty")
        return names


def _mapping(row):
    fields = {}
    for i, label in enumerate(row):
        # A folder value can direct a future scan to a network share. Require explicit mapping.
        if (field := _HEADERS.get(_key(label))) and field != "folder":
            fields.setdefault(field, i)
    return fields


def _strength(row):
    fields = _mapping(row)
    return len(fields) + ("name" in fields), sum(bool(label) for label in row)


def read_table(path, sheet=None, header=None) -> Table:
    """One-based source row number, zero-based column indices. No writes."""
    with _import_errors(), _book(path) as (names, read):
        if not names:
            raise ValueError("empty")
        if sheet is None:
            sheet = names[0]
        if sheet not in names:
            raise ValueError("corrupt")
        rows = list(_bounded_rows(read(sheet)))
    if not any(any(row) for row in rows):
        if len(names) > 1:
            return Table([], [], 1, {})
        raise ValueError("empty")
    if header is None:
        header = max(range(min(len(rows), 50)), key=lambda i: _strength(rows[i])) + 1
    if not 1 <= header <= len(rows):
        raise ValueError("corrupt")
    width = max(map(len, rows))
    for row in rows:
        row.extend([""] * (width - len(row)))
    labels = rows[header - 1]
    return Table(
        [label or f"#{i + 1}" for i, label in enumerate(labels)], rows[header:], header, _mapping(labels)
    )


def _date(value):
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    raise ValueError("bad_date")


def _typed(record):
    if not record.get("name"):
        raise ValueError("missing_name")
    if _BAD in record.values():
        raise ValueError("bad_cell")
    if "deadline" in record:
        record["deadline"] = _date(record["deadline"])
    if "frequency" in record:
        frequency = _FREQUENCIES.get(_key(record["frequency"]))
        if not frequency:
            raise ValueError("bad_frequency")
        record["frequency"] = frequency
    if "schedule" in record or record.get("frequency") == "custom":
        months = [s.strip() for s in record.get("schedule", "").split(",")]
        if any(not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", s) or s.startswith("0000") for s in months):
            raise ValueError("bad_date")
        record["schedule"] = ",".join(months)
    if "required" in record:
        val = record["required"].casefold()
        if val in {"yes", "иә", "да", "true", "1", "+"}:
            record["required"] = True
        elif val in {"no", "жоқ", "нет", "false", "0", "-"}:
            record["required"] = False
        else:
            raise ValueError("bad_bool")
    for key in ("validity", "minimum", "maximum"):
        if key in record:
            if not re.fullmatch(r"[0-9]{1,7}", record[key]):
                raise ValueError("bad_number")
            record[key] = int(record[key])
    if record.get("minimum", 1) > 1:
        record.setdefault("maximum", record["minimum"])
    if record.get("minimum", 1) < 1 or record.get("maximum", 1) < record.get("minimum", 1):
        raise ValueError("bad_number")
    return record


def mapped(table: Table, mapping: dict[str, int], lang="ru") -> tuple[list[dict], list[str]]:
    """Omit empty cells, so a reload need not erase manually entered data."""
    t = TEXT[lang]
    if "name" not in mapping:
        return [], [t["name_required"]]
    if len(set(mapping.values())) != len(mapping) or any(
        key not in HEADERS or type(i) is not int or not 0 <= i < len(table.headers)
        for key, i in mapping.items()
    ):
        return [], [t["bad_mapping"]]
    result, errors = [], []
    seen = {}
    for number, row in enumerate(table.rows, table.header + 1):
        if not any(row):
            continue
        record = {key: row[i] for key, i in mapping.items() if row[i]}
        try:
            _typed(record)
        except ValueError as exc:
            errors.append(f"{t['row']} {number} · {t[str(exc)]}")
            continue
        keys = [
            (key, " ".join(record[key].casefold().split())) for key in ("name", "bin") if record.get(key)
        ]
        previous = next((seen[key] for key in keys if key in seen), None)
        if previous:
            errors.append(f"{t['row']} {number} · {t['duplicate_row']} {previous}")
        else:
            result.append(record)
            seen.update(dict.fromkeys(keys, number))
    return result, errors


@dataclass
class _Totals:
    expected: int = 0
    complete: int = 0
    count: int = 0

    def add(self, cell):
        if cell["required"]:
            self.expected += 1
            self.complete += int(cell["complete"])
            self.count += cell["count"]

    @property
    def ratio(self):
        if self.expected:
            return 100 * self.complete / self.expected
        return None

    def display(self, t):
        return t["none"] if self.ratio is None else f"{self.ratio:.1f}%"


def _comparison(cells, t):
    periods = sorted({c["period"] for c in cells})
    if len(periods) != 2:
        raise ValueError(t["two"])
    grouped = defaultdict(lambda: defaultdict(_Totals))
    for cell in cells:
        key = (cell["organization"], cell["org"])
        grouped[key][cell["period"]].add(cell)
    rows = []
    for key in sorted(grouped):
        a, b = [grouped[key][p] for p in periods]
        diff = "—" if a.ratio is None or b.ratio is None else f"{b.ratio - a.ratio:+.1f}"
        rows.append([key[0], a.display(t), b.display(t), diff])
    return [t["organization"], *periods, t["difference"]], rows


def _summary(cells, t, kind):
    groups = defaultdict(_Totals)
    columns = ["period"]
    if kind == "organizations":
        columns.append("organization")
    elif kind == "owners":
        columns.append("owner")
    for cell in cells:
        key = tuple(cell[col] or "—" for col in columns)
        if kind == "organizations":
            key += (cell["org"],)
        groups[key].add(cell)
    rows = []
    previous = None
    for key, totals in sorted(groups.items()):
        values = [totals.expected, totals.complete, totals.expected - totals.complete, totals.display(t)]
        if kind == "trend":
            change = "—" if previous is None else f"{totals.count - previous:+d}"
            values.extend([totals.count, change])
            previous = totals.count
        rows.append([*key[: len(columns)], *values])
    columns.extend(["expected", "complete", "outstanding", "ratio"])
    if kind == "trend":
        columns.extend(["count", "delta"])
    return [t[col] for col in columns], rows


_FLAGS = {
    "expired": {"expired"},
    "expiring": {"expiring"},
    "duplicates": {"duplicate", "possible"},
    "errors": {"error"},
}


def _documents(docs, t, kind):
    columns = ["period", "organization", "document", "status", "path"]
    extra = {"errors": "reason", "duplicates": "duplicate_of"}.get(kind, "expires")
    rows = []
    for doc in docs:
        flags = dict.fromkeys([doc["status"], *doc.get("flags", [])])
        if not _FLAGS[kind].intersection(flags) and not (kind == "errors" and doc.get("error")):
            continue
        status = ", ".join(t.get(f, f) for f in flags if f)
        value = doc.get(extra, "")
        if extra == "reason":
            code = doc.get("error", "")
            value = t.get(code, code)
        rows.append(
            [
                doc["period"],
                doc.get("organization") or "—",
                doc.get("name") or "—",
                status,
                doc["path"],
                value,
            ]
        )
    return [t[col] for col in (*columns, extra)], rows


def _outstanding(cell):
    return cell["required"] and not cell["complete"] and cell["count"] < cell["minimum"]


def report(kind, cells, docs, lang="ru"):
    """Use a snapshot already filtered by the caller. Count required cells, never duplicate flags."""
    t = TEXT[lang]
    title = REPORTS[lang][kind]
    if kind in _FLAGS:
        headers, rows = _documents(docs, t, kind)
    elif kind == "compare":
        headers, rows = _comparison(cells, t)
    elif kind in ("periods", "organizations", "owners", "trend"):
        headers, rows = _summary(cells, t, kind)
    else:
        if kind == "individual" and len({cell["org"] for cell in cells}) > 1:
            raise ValueError(t["one"])
        columns = [
            "period",
            "organization",
            "document",
            "owner",
            "required",
            "minimum",
            "count",
            "status",
            "deadline",
        ]
        headers = [t[col] for col in columns]
        rows = []
        for cell in cells:
            if kind == "missing" and not _outstanding(cell):
                continue
            rows.append(
                [
                    cell["period"],
                    cell["organization"],
                    cell["name"],
                    cell["owner"],
                    t["yes" if cell["required"] else "no"],
                    cell["minimum"],
                    cell["count"],
                    t.get(cell["status"], cell["status"]),
                    cell["deadline"],
                ]
            )
    return title, headers, rows


REMINDER_FIELDS = ("name", "contact", "period", "today", "deadline", "documents", "owner", "bin")


def validate_template(pattern, lang="ru"):
    """Check the same template rules before saving preferences or generating a draft."""
    try:
        fields = []
        for _, key, spec, conv in Formatter().parse(pattern):
            if key is not None:
                if key not in REMINDER_FIELDS or spec or conv:
                    raise ValueError
                fields.append(key)
        if fields.count("documents") != 1 or len(fields) > 100:
            raise ValueError
    except ValueError:
        raise ValueError(TEXT[lang]["bad_template"]) from None


def reminder(org, period, cells, lang="ru", template=""):
    """Regenerate from current cells at each action. Never send or call a mail client."""
    t = TEXT[lang]
    today = date.today()
    due = []
    items = []
    seen = set()
    for cell in cells:
        if cell["org"] != org["id"] or cell["period"] != period or not _outstanding(cell):
            continue
        if cell["rule"] in seen:
            continue
        seen.add(cell["rule"])
        label = cell["name"]
        if cell["minimum"] > 1:
            label += " (" + t["more"].format(n=cell["minimum"] - cell["count"]) + ")"
        items.append(f"{len(items) + 1}. {label}")
        if cell.get("deadline"):
            deadline = date.fromisoformat(cell["deadline"])
            if deadline >= today:
                due.append(deadline)
    if not items:
        return "", ""
    values = {key: org.get(key) or "" for key in ("name", "contact", "owner", "bin")}
    fmt = "%Y-%m-%d" if lang == "en" else "%d.%m.%Y"
    values.update(
        period=period,
        today=today.strftime(fmt),
        deadline=min(due, default=today + timedelta(days=4)).strftime(fmt),
        documents="\n".join(items),
    )
    pattern = template or TEMPLATES[lang]
    validate_template(pattern, lang)
    return t["subject"].format(period=period), pattern.format_map(values)


def _address(email, subject):
    email = email.strip()
    if email and not re.fullmatch(r"[\w.+-]+@[\w.-]+", email):
        raise ValueError("email")
    if re.search(r"[\x00-\x1f\x7f]", subject):
        raise ValueError("subject")
    return email


def mailto(email, subject, body):
    recipient = _address(email, subject)
    query = urlencode({"subject": subject, "body": body}, quote_via=quote)
    return "mailto:" + quote(recipient, safe="@") + "?" + query


@contextmanager
def _atomic(path):
    """Write beside the destination, preserving the previous export on failure."""
    target = Path(path)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=target.suffix) as tmp:
        draft = Path(tmp.name)
    try:
        yield draft
        os.replace(draft, target)
    finally:
        draft.unlink(missing_ok=True)


def eml(path, email, subject, body):
    recipient = _address(email, subject)
    msg = EmailMessage(policy=policy.SMTP)
    msg["X-Unsent"] = "1"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)
    with _atomic(path) as dest:
        dest.write_bytes(msg.as_bytes())


_INK = "162F49"
_ACCENT = "08796E"
_MUTED = "476482"
_WASH = "EEF5F7"


def _csv_safe(value):
    if isinstance(value, str) and (
        re.match(r"^[\s\ufeff\u200b]*[=+\-@＝＋－＠]", value) or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value
    return value


def _widths(headers, rows):
    widths = [max(12, min(32, len(col) + 4)) for col in headers]
    for row in rows[:100]:
        for i, value in enumerate(row):
            widths[i] = max(widths[i], min(44, len(str(value)) + 3))
    return widths


def _xlsx(path, title, info, headers, rows, t):
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    if len(rows) + 4 > _MAX_ROWS or len(headers) > 16384:
        raise ValueError(t["oversized"])
    book = Workbook(write_only=True)
    sheet = book.create_sheet("DocCheck")
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "B5"
    for i, width in enumerate(_widths(headers, rows), 1):
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{len(rows) + 4}"
    sheet.row_dimensions[1].height = 30
    sheet.row_dimensions[2].height = 22
    sheet.row_dimensions[4].height = 28
    fonts = [
        Font(name="Calibri", size=size, bold=bold, color=color)
        for size, bold, color in (
            (17, True, _INK),
            (10, False, _MUTED),
            (11, True, "FFFFFF"),
            (11, False, _INK),
        )
    ]
    fills = [PatternFill("solid", fgColor=color) for color in (_ACCENT, _WASH, "FFFFFF")]
    align = Alignment(wrap_text=True, vertical="center")

    def cell(value, style, stripe=0):
        result = WriteOnlyCell(sheet, value=value)
        if isinstance(value, str):
            result.data_type = "s"  # Preserve literal formulas and leading zeroes as text.
        result.font = fonts[style]
        if style >= 2:
            result.fill = fills[0 if style == 2 else stripe + 1]
            result.alignment = align
        return result

    sheet.append([cell(title, 0)])
    sheet.append([cell(info, 1)])
    sheet.append([])
    sheet.append([cell(col, 2) for col in headers])
    for i, row in enumerate(rows):
        sheet.append([cell(value, 3, i % 2) for value in row])
    book.save(path)


def _docx(path, title, info, headers, rows, t):
    """Write only WordprocessingML text and layout; no external relationships or fields."""
    from xml.etree.ElementTree import Element, SubElement, tostring

    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    types = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Target="word/document.xml" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
        "</Relationships>"
    )

    def paragraph(parent, value, color=_INK, bold=False, size=18):
        p = SubElement(parent, "w:p")
        ppr = SubElement(p, "w:pPr")
        SubElement(ppr, "w:spacing", {"w:before": "70", "w:after": "70"})
        run = SubElement(p, "w:r")
        props = SubElement(run, "w:rPr")
        SubElement(props, "w:rFonts", {"w:ascii": "Calibri", "w:hAnsi": "Calibri"})
        if bold:
            SubElement(props, "w:b")
        SubElement(props, "w:color", {"w:val": color})
        SubElement(props, "w:sz", {"w:val": str(size)})
        for i, line in enumerate(("" if value is None else str(value)).splitlines()):
            if i:
                SubElement(run, "w:br")
            SubElement(run, "w:t", {"xml:space": "preserve"}).text = line

    def xml(element):
        return tostring(element, encoding="utf-8")

    measures = _widths(headers, rows)
    widths = [str(int(15000 * width / sum(measures))) for width in measures]
    grid = Element("w:tblGrid")
    for width in widths:
        SubElement(grid, "w:gridCol", {"w:w": width})
    heading = Element("w:body")
    paragraph(heading, title, _INK, True, 36)
    paragraph(heading, info, _MUTED, False, 20)

    def make_row(values, i):
        row = Element("w:tr")
        if not i:
            SubElement(SubElement(row, "w:trPr"), "w:tblHeader")
        for width, value in zip(widths, values):
            cell = SubElement(row, "w:tc")
            props = SubElement(cell, "w:tcPr")
            SubElement(props, "w:tcW", {"w:w": width, "w:type": "dxa"})
            shade = _ACCENT if not i else (_WASH if i % 2 else "FFFFFF")
            SubElement(props, "w:shd", {"w:val": "clear", "w:fill": shade})
            paragraph(cell, value, _INK if i else "FFFFFF", not i)
        return xml(row)

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr("[Content_Types].xml", types)
        book.writestr("_rels/.rels", rels)
        with book.open("word/document.xml", "w") as stream:
            stream.write(f'<w:document xmlns:w="{namespace}"><w:body>'.encode())
            for p in heading:
                stream.write(xml(p))
            stream.write(
                b'<w:tbl><w:tblPr><w:tblW w:w="15000" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
            )
            stream.write(xml(grid))
            stream.write(make_row(headers, 0))
            for i, row in enumerate(rows, 1):
                stream.write(make_row(row, i))
            stream.write(
                b'</w:tbl><w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
                b'<w:pgMar w:top="850" w:right="850" w:bottom="850" w:left="850" '
                b'w:header="600" w:footer="600" w:gutter="0"/></w:sectPr></w:body></w:document>'
            )


def _pdf(path, title, info, headers, rows, t):
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import (
        QColor,
        QFont,
        QFontDatabase,
        QFontMetricsF,
        QGuiApplication,
        QPageLayout,
        QPageSize,
        QPainter,
        QPdfWriter,
        QTextLayout,
        QTextOption,
    )

    if not QGuiApplication.instance():
        raise RuntimeError("PDF export requires QGuiApplication")
    from . import ROOT

    if not getattr(_pdf, "fonts", None):
        ids = [
            QFontDatabase.addApplicationFont(str(ROOT / "assets/fonts" / file))
            for file in ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf")
        ]
        if -1 in ids:
            raise RuntimeError("Missing PDF fonts")
        _pdf.fonts = QFontDatabase.applicationFontFamilies(ids[0])
    writer = QPdfWriter(str(path))
    writer.setResolution(144)
    writer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.A4),
            QPageLayout.Landscape,
            QMarginsF(11, 11, 11, 11),
            QPageLayout.Millimeter,
        )
    )
    writer.setTitle(title)
    writer.setCreator("DocCheck")
    painter = QPainter(writer)
    if not painter.isActive():
        raise OSError("PDF")
    w, h = writer.width(), writer.height()
    widths = _widths(headers, rows)
    xs = [round(sum(widths[:n]) * w / sum(widths)) for n in range(len(widths) + 1)]
    pad = 9
    font = QFont(_pdf.fonts[0])
    font.setStyleStrategy(QFont.NoFontMerging)
    font.setPointSizeF(8.5)
    bold = QFont(font)
    bold.setBold(True)
    metrics = QFontMetricsF(bold, writer)
    line = int(metrics.lineSpacing() + 4)
    number = 0
    bottom = h - 50
    y = 0
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)

    def wrap(text, width, face):
        parts = []
        for paragraph in ("" if text is None else str(text)).split("\n"):
            if not paragraph:
                parts.append("")
                continue
            layout = QTextLayout(paragraph, face, writer)
            layout.setTextOption(option)
            layout.beginLayout()
            while (part := layout.createLine()).isValid():
                part.setLineWidth(width)
                # QTextLine indices are UTF-16 units, unlike Python str indices.
                parts.append((part.textStart(), part.textLength()))
            layout.endLayout()
            # Convert this paragraph's offsets without ever cutting a surrogate pair.
            data = paragraph.encode("utf-16-le")
            for k in range(len(parts) - layout.lineCount(), len(parts)):
                start, length = parts[k]
                parts[k] = data[2 * start : 2 * (start + length)].decode("utf-16-le")
        return parts

    def draw_row(values, stripe, heading=False):
        nonlocal y
        face = bold if heading else font
        cells = [wrap(value, xs[i + 1] - xs[i] - 2 * pad, face) for i, value in enumerate(values)]
        lines = max(map(len, cells))
        offset = 0
        while offset < lines:
            fit = (bottom - y - 2 * pad) // line
            if fit <= 0:
                if heading:
                    raise ValueError(t["oversized"])
                new_page()
                fit = (bottom - y - 2 * pad) // line
                if fit <= 0:
                    raise ValueError(t["oversized"])
            n = min(fit, lines - offset)
            height = 2 * pad + n * line
            if heading or stripe:
                painter.fillRect(0, y, w, height, QColor("#" + (_ACCENT if heading else _WASH)))
            painter.setFont(face)
            painter.setPen(QColor("#ffffff" if heading else "#" + _INK))
            for i, parts in enumerate(cells):
                for j, part in enumerate(parts[offset : offset + n]):
                    painter.drawText(xs[i] + pad, y + pad + (j + 1) * line - 6, part)
            y += height
            offset += n

    def new_page():
        nonlocal y, number
        if number and not writer.newPage():
            raise OSError("PDF")
        number += 1
        painter.setPen(QColor("#" + _ACCENT))
        painter.setFont(bold)
        painter.drawText(0, 20, "DocCheck")
        heading = QFont(bold)
        heading.setPointSize(16)
        painter.setFont(heading)
        painter.setPen(QColor("#" + _INK))
        painter.drawText(0, 67, QFontMetricsF(heading, writer).elidedText(title, Qt.ElideRight, w))
        painter.setFont(font)
        painter.setPen(QColor("#" + _MUTED))
        painter.drawText(0, 103, metrics.elidedText(info, Qt.ElideRight, w))
        painter.drawLine(0, bottom + 12, w, bottom + 12)
        painter.drawText(QRectF(0, bottom + 18, w, 28), Qt.AlignRight, f"{t['page']} {number}")
        y = 130
        draw_row(headers, False, True)

    try:
        new_page()
        for i, row in enumerate(rows):
            draw_row(row, i % 2)
    finally:
        painter.end()


def export(path, title, headers, rows, lang="ru", subtitle=""):
    """Export one snapshot. CSV is a plain importable table, JSON keeps exact values and metadata."""
    suffix = Path(path).suffix.lower()
    t = TEXT[lang]
    stamp = datetime.now().astimezone()
    rows = list(rows)
    if not headers or any(len(row) != len(headers) for row in rows):
        raise ValueError(t["bad_mapping"])
    info = f"DocCheck   /   {stamp:%Y-%m-%d %H:%M}   /   {t['rows']}   {len(rows)}"
    if subtitle:
        info += "   /   " + subtitle
    if suffix in (".xlsx", ".docx"):
        for row in (headers, [title, info], *rows):
            for value in row:
                if isinstance(value, str):
                    if suffix == ".xlsx" and len(value) > 32767:
                        raise ValueError(t["oversized"])
                    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value):
                        raise ValueError(t["unsafe"])
    with _atomic(path) as target:
        if suffix == ".csv":
            with target.open("w", encoding="utf-8-sig", newline="") as output:
                writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_ALL)
                writer.writerow(map(_csv_safe, headers))
                for row in rows:
                    writer.writerow(map(_csv_safe, row))
        elif suffix == ".json":
            with target.open("w", encoding="utf-8") as output:
                json.dump(
                    {
                        "title": title,
                        "filters": subtitle,
                        "generated": stamp.isoformat(),
                        "headers": headers,
                        "rows": rows,
                    },
                    output,
                    ensure_ascii=False,
                    allow_nan=False,
                    indent=2,
                )
        elif suffix in (".xlsx", ".docx", ".pdf"):
            write = {".xlsx": _xlsx, ".docx": _docx, ".pdf": _pdf}[suffix]
            write(target, title, info, headers, rows, t)
        else:
            raise ValueError(t["unsupported"])
