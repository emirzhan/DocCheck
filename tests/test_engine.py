# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
import hashlib
import io
import stat
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

from doccheck import ROOT
from doccheck.engine import Classifier, duplicates, extract, render_pdf, safe_bytes, walk
from doccheck.readers import LIMIT, TEXT_LIMIT, validate_office

ORGS = [
    {"id": 1, "name": "ТОО «Альфа»", "bin": "000000000001", "short": "Alpha"},
    {"id": 2, "name": "ЖШС «Бета»", "bin": "000000000002", "short": "Beta"},
]
RULES = [
    {"id": 3, "name": "Товарная накладная", "aliases": "накладная, delivery note, жүкқұжат"},
    {"id": 4, "name": "Банковская выписка", "aliases": "выписка, bank statement, банк көшірмесі"},
]
CONTENT = "ТОО Альфа Банковская выписка за ноябрь 2026 года"


def result(text=CONTENT, path="1.txt", **kwargs):
    rules = [RULES[0], RULES[1] | kwargs]
    return Classifier(ORGS, rules, "2026-11").classify(path, {"text": text})


@pytest.mark.parametrize(
    ("text", "path", "expected"),
    [
        (CONTENT, "1.txt", "received"),
        ("БИН 000000000001 выписка 30.11.2026", "1.txt", "received"),
        ("Alpha, Bank statement 2026/11/01", "1.txt", "received"),
        ("ЖШС Бета Қараша 2026 Банк көшірмесі", "1.txt", "received"),
        ("Банковская выписка", "Альфа/2026/ноябрь/1.txt", "received"),
        ("Alpha 2026-11", "bank_statement.txt", "received"),
        ("Альфа Выписка 09-2026", "1.txt", "wrong_period"),
        (CONTENT, "выписка_октябрь.pdf", "review"),
        (CONTENT, "накладная.pdf", "review"),
        (CONTENT, "Бета/1.png", "review"),
        (CONTENT + " БИН 000000000002", "1.txt", "review"),
        (CONTENT + " BIN 999999999999", "1.txt", "review"),
        (CONTENT + " 31.11.2026", "1.txt", "review"),
        ("Альфа выписка 2026-99", "1.txt", "review"),
        ("Альфа выписка ноябрь", "1.txt", "review"),
        ("выписка 11-2026", "1.txt", "review"),
        ("Альфа ноябрь 2026", "банковская выпска.txt", "review"),
        ("", "Альфа выписка ноябрь 2026.jpg", "review"),
        ("Альфа 11-2026", "неизвестно.txt", "unknown"),
    ],
)
def test_matching(text, path, expected):
    record = result(text, path)
    assert record["status"] == expected, record
    assert 0 <= record["score"] <= 100
    assert "text" not in record
    if expected == "received":
        assert record["org"] and record["rule"] == 4 and record["period"] == "2026-11"


def test_conflicting_requisites():
    c = Classifier(ORGS + [{"id": 42, "name": "Гамма", "reg": ORGS[0]["bin"]}], RULES, "2026-11")
    record = c.classify("a.txt", {"text": CONTENT + " БИН 000000000001"})
    assert record["status"] == "review" and "wrong_org" in record["flags"]
    assert record["org"] is None


def test_bound_folder(tmp_path):
    c = Classifier([ORGS[0] | {"folder": str(tmp_path)}], RULES, "2026-11")
    record = c.classify(str(tmp_path / "sub" / "file.txt"), {"text": "выписка 2026-11"})
    assert record["org"] == 1 and record["status"] == "received"


def test_custom_rules():
    assert result("Альфа 11-2026 транзакции", keywords="транзакции")["status"] == "received"
    assert result("Альфа 11-2026 КЗ0001", pattern=r"КЗ\d{4}")["status"] == "received"
    assert "failed_check" in result(check=r"IBAN\s+\w+")["reasons"]
    assert "bad_format" in result(formats=".pdf, jpg")["reasons"]
    assert result(pattern="[")["error"] == "bad_rule"
    assert result("a" * 10_000 + "!", pattern=r"(a+)+$")["error"] == "bad_rule"
    assert result("Альфа выписка", frequency="once")["status"] == "received"
    assert result("Альфа выписка 2026", frequency="yearly")["status"] == "received"
    assert result("Альфа выписка 2026-10", frequency="quarterly")["status"] == "received"
    assert result("Альфа выписка 2026-09", frequency="quarterly")["status"] == "wrong_period"


def test_expiry():
    day = date.today() + timedelta(days=4)
    soon = result(CONTENT + f" Действует до {day}")
    assert soon["expires"] == day.isoformat() and soon["status"] == "expiring"
    assert result(CONTENT + " Valid until 01/01/2020")["status"] == "expired"
    assert result(CONTENT + " Жарамдылық мерзімі 01/01/2020")["status"] == "expired"
    assert result(CONTENT + " Действителен до 20 декабря 2020")["status"] == "expired"
    assert result(CONTENT + " Valid through December 20, 2020")["status"] == "expired"
    assert result(CONTENT + " 31 ноября 2026")["status"] == "review"
    assert result(CONTENT, validity=5)["status"] == "review"
    assert result(CONTENT + " 30.11.2026", validity=5)["expires"] == "2026-12-05"
    assert result(CONTENT + " 30 ноября 2026", validity=5)["expires"] == "2026-12-05"


def test_duplicate_families():
    c = Classifier(ORGS, RULES, "2026-11")

    def doc(path, text):
        meta = {"text": text, "sha": hashlib.sha256(text.encode()).hexdigest()}
        return c.classify(path, meta) | {"path": path}

    text = CONTENT + " № AB-12"
    original = doc("a/1.txt", text)
    copy = doc("b/1.txt", text + " дополнено")
    dup = doc("октябрь/2.txt", text)
    other = doc("c/1.txt", CONTENT + " № AB-13")
    normalized = doc("d/2.docx", text.upper())
    docs = [copy, other, dup, original, normalized]
    duplicates(docs)
    assert not original["duplicate_of"] and not other["duplicate_of"]
    assert "possible" in copy["flags"] and "possible" in normalized["flags"]
    assert "duplicate" in dup["flags"] and dup["status"] == "review"
    assert dup["duplicate_of"] == original["path"]
    dup["status"] = "manual"
    duplicates(docs)
    assert not dup["duplicate_of"] and original["duplicate_of"] == dup["path"]


def test_wrong_period_and_duplicate_are_independent():
    docs = [result("Альфа выписка ноябрь 2025") | {"path": p, "sha": "abc"} for p in ("p", "q")]
    duplicates(docs)
    assert {"duplicate", "wrong_period"} <= set(docs[1]["flags"])
    assert docs[1]["status"] == "wrong_period"


def test_possible_repeated_scan():
    docs = [
        dict(path=p, status="review", image_hash=h)
        for p, h in [("a", "abcdef1234567890"), ("b", "abcfef1234567890")]
    ]
    duplicates(docs)
    assert "possible" in docs[1]["flags"]


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("document", b"hello", "unsupported"),
        ("macro.exe", b"MZ", "unsupported"),
        ("bad.pdf", b"broken", "corrupt"),
        ("empty.xml", b"", "empty"),
        ("empty.txt", b"     ", "empty"),
        ("bad.xlsx", b"broken", "corrupt"),
        ("bad.xls", b"MZ", "corrupt"),
        ("bad.png", b"not png", "corrupt"),
        ("bad.txt", b"MZ\x00\x01\x02\x00", "corrupt"),
        ("bad.xml", b"<x>", "corrupt"),
        ("bad.xml", b'<!DOCTYPE doc [<!ENTITY test SYSTEM "file:///foo">]><doc>&test;</doc>', "unsafe"),
    ],
)
def test_invalid_input(tmp_path, name, data, code):
    target = tmp_path / name
    target.write_bytes(data)
    assert extract(target)["error"] == code


def test_over_limit(tmp_path):
    target = tmp_path / "big.txt"
    with target.open("wb") as out:
        out.truncate(LIMIT + 1)
    assert extract(target)["error"] == "oversized"
    target.write_text(CONTENT + "!" * TEXT_LIMIT, encoding="utf8")
    extracted = extract(target)
    assert extracted["truncated"] and len(extracted["text"]) <= TEXT_LIMIT
    assert Classifier(ORGS, RULES, "2026-11").classify(target, extracted)["status"] == "review"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_truncated_unicode_keeps_whole_characters(tmp_path, encoding):
    text = "A" + "Ж" * (2 * TEXT_LIMIT + 10) if encoding == "utf-8" else "📄" * (TEXT_LIMIT + 10)
    target = tmp_path / "large.txt"
    target.write_bytes(text.encode(encoding))
    result = extract(target)
    assert not result["error"] and result["truncated"]
    assert result["text"] == text[:TEXT_LIMIT]


def test_exact_text_limit(tmp_path):
    target = tmp_path / "full.xml"
    text = "X" * (TEXT_LIMIT - 2)
    target.write_text(f"<rows><r>A</r><r>{text}</r></rows>", encoding="utf8")
    result = extract(target)
    assert not result.get("truncated") and result["text"] == "A " + text


def test_xlsx_docx_xml_csv(tmp_path):
    import docx
    import openpyxl

    wb = openpyxl.Workbook()
    wb.active.append([CONTENT, "=1+1"])
    wb.create_sheet().append(["second"])
    wb.save(tmp_path / "a.xlsx")
    word = docx.Document()
    word.add_paragraph(CONTENT)
    word.save(tmp_path / "a.docx")
    (tmp_path / "a.xml").write_text(f"<root><document>{CONTENT}</document></root>", encoding="utf8")
    (tmp_path / "a.csv").write_text(CONTENT, encoding="cp1251")
    (tmp_path / "a.txt").write_text(CONTENT, encoding="utf-16")
    for path in tmp_path.iterdir():
        x = extract(path)
        assert CONTENT in x["text"] and not x["error"], (path, x)
        if path.suffix == ".xlsx":
            assert "second" in x["text"] and "=1+1" not in x["text"]


def test_legacy_xls():
    data = extract(ROOT / "examples" / "synthetic.xls")
    assert not data["error"] and CONTENT in data["text"]
    assert "000000000001" in data["text"] and "2026-11-20" in data["text"]


def test_pdf_password_and_render(tmp_path):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=620, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 14 Tf 80 600 Td (Alpha Bank statement 2026-11) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.add_blank_page(width=620, height=800)
    path = tmp_path / "doc.pdf"
    writer.write(str(path))
    assert "Alpha Bank statement" in extract(path)["text"]
    image, pages = render_pdf(path, 1, 2)
    assert image.size == (1240, 1600) and pages == 2
    writer.encrypt("synthetic")
    writer.write(str(path))
    assert extract(path)["error"] == "protected"


def _zip(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in entries:
            z.writestr(name, content)
    return out.getvalue()


def test_archive(tmp_path):
    path = tmp_path / "docs.zip"
    path.write_bytes(_zip([("sub/а.txt", CONTENT), ("inner.zip", _zip([("a.txt", b"test")]))]))
    records = list(walk([tmp_path, path]))
    assert len(records) == 2 and records[1][-1] == "unsafe"
    doc, stamp, err = records[0]
    assert stamp and not err and extract(doc)["text"] == CONTENT
    assert not (tmp_path / "sub").exists()
    with pytest.raises(ValueError):
        safe_bytes(str(path) + "!/inner.zip!/a.txt")


def test_corrupt_member_does_not_block_other_documents(tmp_path):
    path = tmp_path / "damaged.zip"
    data = bytearray(_zip([("bad.txt", CONTENT), ("good.txt", CONTENT)]))
    data[data.index(b"bad.txt") + len(b"bad.txt")] = 0xFF  # Damaged start of the compressed data.
    path.write_bytes(data)
    with pytest.raises(ValueError, match="corrupt"):
        safe_bytes(f"{path}!/bad.txt")
    assert [extract(p)["error"] for p, *_ in walk([path])] == ["corrupt", ""]


@pytest.mark.parametrize(
    "bad", ["../out.txt", r"..\out.txt", r"C:\escape.txt", "/etc/hosts", "a//b", "foo.zip!/bar"]
)
def test_zip_slip(tmp_path, bad):
    path = tmp_path / "unsafe.zip"
    path.write_bytes(_zip([(bad, "bad")]))
    assert list(walk([tmp_path]))[0][-1] == "unsafe"


def test_zip_limits_and_links(tmp_path):
    path = tmp_path / "z.zip"
    path.write_bytes(_zip([("a.txt", "a" * 100000)]))
    assert list(walk([tmp_path]))[0][-1] == "oversized"
    member = zipfile.ZipInfo("link.txt")
    member.external_attr = (stat.S_IFLNK | 0o777) << 16
    path.write_bytes(_zip([(member, "other.txt")]))
    assert list(walk([tmp_path]))[0][-1] == "unsafe"
    with pytest.raises(ValueError, match="unsafe"):
        validate_office(
            _zip([("xl/workbook.xml", "x"), ("[Content_Types].xml", "x"), ("xl/vbaProject.bin", "x")]),
            "xlsx",
        )


def test_folder_denied(monkeypatch, tmp_path):
    def deny(_):
        raise PermissionError

    monkeypatch.setattr(Path, "iterdir", deny)
    assert list(walk([tmp_path])) == [(str(tmp_path), "", "access")]


@pytest.mark.parametrize("suffix", ["png", "jpg", "jpeg", "tiff", "webp"])
def test_image(suffix, tmp_path):
    from PIL import Image

    path = tmp_path / f"image.{suffix}"
    Image.new("L", (100, 100), 255).save(path)
    assert not extract(path)["error"]
    assert extract(path, ocr=True, lang="../../fake")["error"] == "ocr_failed"


@pytest.mark.parametrize(
    ("text", "lang", "word", "rotate", "suffix"),
    [
        ("Банковская выписка\nТОО Альфа ноябрь 2026", "rus+kaz+eng", "выписка", 0, "pdf"),
        ("Банк көшірмесі\nҚараша 2026", "kaz", "көшірмесі", 0, "jpg"),
        ("Alpha bank statement\nNovember 2026", "eng", "statement", 90, "png"),
    ],
)
def test_ocr(text, lang, word, rotate, suffix, tmp_path):
    from PIL import Image, ImageDraw, ImageFont

    pytest.importorskip("tesserocr")
    if not any((p / "tessdata" / "kaz.traineddata").exists() for p in (ROOT, Path(sys.prefix))):
        pytest.skip("Install local OCR models using scripts/models.py")
    try:
        font = ImageFont.truetype("arial.ttf", 68)
    except OSError:
        pytest.skip("Synthetic OCR fixture needs Arial")
    img = Image.new("RGB", (1200, 400), "white")
    ImageDraw.Draw(img).text((30, 35), text, font=font, fill="black")
    p = tmp_path / f"scan.{suffix}"
    img.rotate(rotate, expand=True).save(p)
    data = extract(p, ocr=True, lang=lang)
    assert data["ocr"] and word in data["text"].casefold(), data
