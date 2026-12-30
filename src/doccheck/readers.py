# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Bounded local input. Archive members are virtual paths, never extracted."""

import codecs
import hashlib
import io
import os
import re
import stat
import struct
import threading
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path

from defusedxml import ElementTree

LIMIT = 32 * 1024**2
ARCHIVE_LIMIT = 128 * 1024**2
TEXT_LIMIT = 150_000
IMAGE_LIMIT = 24_000_000
PAGES = 100
_PDF_LOCK = threading.RLock()
_CURRENT = threading.local()
_IMAGES = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "tiff": "TIFF", "tif": "TIFF", "webp": "WEBP"}
_SUPPORTED = {*_IMAGES, "txt", "csv", "xml", "docx", "xlsx", "xls", "pdf"}


def _read(path, limit):
    try:
        if not stat.S_ISREG(os.stat(path, follow_symlinks=False).st_mode):
            raise ValueError("unsafe")
        with open(path, "rb") as f:
            expected = os.fstat(f.fileno()).st_size
            if expected > limit:
                raise ValueError("oversized")
            data = f.read(expected + 1)
            if len(data) != expected:
                raise ValueError("access")
    except OSError:
        raise ValueError("access") from None
    if not data:
        raise ValueError("empty")
    return data


@contextmanager
def _archive(data):
    # Check the central directory bounds before ZipFile allocates ZipInfo objects.
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65557))
    if not data.startswith((b"PK\x03\x04", b"PK\x05\x06")) or end < 0 or len(data) < end + 22:
        raise ValueError("corrupt")
    n, size, offset = struct.unpack_from("<HII", data, end + 10)
    if not n:
        raise ValueError("empty")
    if n > 4096 or size > 2**20 or offset + size != end:
        raise ValueError("oversized")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if len(z.infolist()) != n:
                raise ValueError("corrupt")
            total = 0
            names = set()
            for entry in z.infolist():
                name = entry.filename
                total += entry.file_size
                if (
                    total > ARCHIVE_LIMIT
                    or entry.file_size > LIMIT
                    or entry.file_size > 200 * max(1, entry.compress_size)
                ):
                    raise ValueError("oversized")
                if entry.flag_bits & 1:
                    raise ValueError("protected")
                if (
                    entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or stat.S_ISLNK(entry.external_attr >> 16)
                    or re.search(r"[:\\\x00-\x1f]|!/", entry.orig_filename)
                    or len(name) > 1024
                    or name.casefold() in names
                    or any(p in ("", ".", "..") for p in name.removesuffix("/").split("/"))
                ):
                    raise ValueError("unsafe")
                names.add(name.casefold())
            yield z
    except (zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError, EOFError):
        raise ValueError("corrupt") from None


def _member(z, name):
    try:
        data = z.read(name)
    except (KeyError, zipfile.BadZipFile, EOFError, RuntimeError, zlib.error):
        raise ValueError("corrupt") from None
    if not data:
        raise ValueError("empty")
    return data


def safe_bytes(path):
    """Read a regular file or one ZIP member. No path from a ZIP is opened on disk."""
    path = os.fspath(path)
    outer, sep, inner = path.partition("!/")
    if not sep and os.name == "nt":
        outer, sep, inner = path.partition("!\\")
        inner = inner.replace("\\", "/")
    if not sep:
        return _read(path, LIMIT)
    if not outer.lower().endswith(".zip") or "!/" in inner:
        raise ValueError("unsafe")
    active = getattr(_CURRENT, "entry", None)
    if active and active[0] == outer:
        return _member(active[1], inner)
    with _archive(_read(outer, ARCHIVE_LIMIT)) as z:
        return _member(z, inner)


def validate_office(data, kind):
    if data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        raise ValueError("protected")
    with _archive(data) as z:
        required = {"xlsx": "xl/workbook.xml", "docx": "word/document.xml"}[kind]
        if required not in z.namelist() or "[Content_Types].xml" not in z.namelist():
            raise ValueError("corrupt")
        if any(name.lower().endswith("vbaproject.bin") for name in z.namelist()):
            raise ValueError("unsafe")


def _entries(path, stamp):
    if path.suffix.lower() != ".zip":
        yield str(path), stamp, ""
        return
    try:
        with _archive(_read(path, ARCHIVE_LIMIT)) as z:
            previous = getattr(_CURRENT, "entry", None)
            _CURRENT.entry = (str(path), z)
            try:
                for item in z.infolist():
                    if not item.is_dir():
                        code = "unsafe" if item.filename.lower().endswith(".zip") else ""
                        yield f"{path}!/{item.filename}", f"{stamp}:{item.CRC}:{item.file_size}", code
            finally:
                _CURRENT.entry = previous
    except ValueError as exc:
        yield str(path), stamp, str(exc)
    except Exception:
        yield str(path), stamp, "corrupt"


def walk(roots):
    """Depth-first enumeration without following symlinks, junctions or special files."""
    seen = set()
    stack = [Path(p).absolute() for p in reversed(roots) if p]
    while stack:
        path = stack.pop()
        if path in seen:
            continue
        seen.add(path)
        try:
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or path.is_junction() or "!/" in str(path):
                yield str(path), "", "unsafe"
            elif stat.S_ISDIR(info.st_mode):
                stack.extend(sorted(path.iterdir(), reverse=True))
            elif stat.S_ISREG(info.st_mode):
                yield from _entries(path, f"{info.st_mtime_ns}:{info.st_size}")
            else:
                yield str(path), "", "unsafe"
        except OSError:
            yield str(path), "", "access"


def _decode(data, *, partial=False):
    # A bounded prefix may end partway through a UTF-8 character or a UTF-16 pair.
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = codecs.getincrementaldecoder("utf-16")().decode(data, final=not partial)
    else:
        try:
            text = codecs.getincrementaldecoder("utf-8-sig")().decode(data, final=not partial)
        except UnicodeDecodeError:
            text = data.decode("cp1251")
    if re.search(r"[\x00-\x08\x0b\x0e-\x1a]", text):
        raise ValueError("corrupt")
    return text


def _xml_chunks(data, tags=None):
    try:
        for _, node in ElementTree.iterparse(io.BytesIO(data), events=["end"], forbid_dtd=True):
            if not tags or node.tag.rsplit("}", 1)[-1] in tags:
                if node.text and node.text.strip():
                    yield node.text
                if node.tail and node.tail.strip():
                    yield node.tail
            node.clear()
    except ElementTree.ParseError:
        raise ValueError("corrupt") from None
    except ValueError:
        raise ValueError("unsafe") from None


def _office(data, kind):
    if kind == "docx":
        validate_office(data, kind)
        with _archive(data) as z:
            yield from _xml_chunks(z.read("word/document.xml"), {"t"})
        return

    # Reuse the bounded import reader to preserve dates and leading zeroes.
    from .exchange import spreadsheet_values

    yield from spreadsheet_values(data, kind)


def _ocr(image, lang, result):
    import subprocess
    import sys

    from PIL import ImageFilter, ImageOps

    if not re.fullmatch(r"(?:rus|kaz|eng)(?:\+(?:rus|kaz|eng)){0,2}", lang):
        raise ValueError("ocr_failed")
    image = ImageOps.grayscale(image)
    image.thumbnail((2800, 2800))
    image = ImageOps.autocontrast(image.filter(ImageFilter.MedianFilter(3)), cutoff=1)
    result["ocr"] = True
    try:
        try:
            import tesserocr

            from . import ROOT
        except ImportError:
            tesserocr = None
        if tesserocr:
            for location in (ROOT / "tessdata", Path(sys.prefix) / "tessdata"):
                if not all((location / (x + ".traineddata")).is_file() for x in lang.split("+")):
                    continue
                with tesserocr.PyTessBaseAPI(
                    path=str(location), lang=lang, psm=tesserocr.PSM.SINGLE_BLOCK
                ) as api:
                    best = ("", -1)
                    # Try other orientations only on weak reads, avoiding OSD on short labels.
                    for angle in (0, 90, 270, 180):
                        api.SetImage(image.rotate(angle, expand=True) if angle else image)
                        if not api.Recognize(timeout=12_000):
                            raise ValueError("ocr_failed")
                        text, quality = api.GetUTF8Text(), api.MeanTextConf()
                        if text.strip() and quality > best[1]:
                            best = text, quality
                        if best[1] >= 78:
                            break
                    result["weak"] = result.get("weak", False) or best[1] < 65
                    return best[0]
        # No shell, no file paths taken from the document, no temp images.
        dirs = [d for d in os.get_exec_path() if os.path.isabs(d)]
        if os.name == "nt":
            dirs.append(r"C:\Program Files\Tesseract-OCR")
        exe = next(
            (
                str(candidate)
                for directory in dirs
                if (
                    candidate := Path(directory) / ("tesseract.exe" if os.name == "nt" else "tesseract")
                ).is_file()
                and os.access(candidate, os.X_OK)
            ),
            None,
        )
        if not exe:
            raise ValueError("ocr_failed")
        png = io.BytesIO()
        image.save(png, format="PNG")
        result["weak"] = True
        proc = subprocess.run(
            [exe, "stdin", "stdout", "-l", lang, "--psm", "1"],
            input=png.getvalue(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=35,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return proc.stdout.decode("utf-8", "replace")
    except Exception:
        raise ValueError("ocr_failed") from None


def _image(data, kind):
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(data), formats=[_IMAGES[kind]]) as image:
        if image.width * image.height > IMAGE_LIMIT:
            raise ValueError("oversized")
        multi = getattr(image, "is_animated", False)
        return ImageOps.exif_transpose(image).convert("RGB"), multi


def _fingerprint(image):
    # Difference hash. Uniform scans have no discriminative power.
    vals = image.convert("L").resize((9, 8)).tobytes()
    bits = sum((vals[i] > vals[i + 1]) << j for j, i in enumerate(i for i in range(72) if i % 9 < 8))
    return f"{bits:016x}" if 7 <= bits.bit_count() <= 57 else ""


@contextmanager
def _pdf(data):
    import pypdfium2 as pdfium

    if not data.startswith(b"%PDF-"):
        raise ValueError("corrupt")
    with _PDF_LOCK:
        try:
            with pdfium.PdfDocument(data) as doc:
                if not len(doc):
                    raise ValueError("empty")
                yield doc
        except pdfium.PdfiumError as exc:
            raise ValueError("protected" if "password" in str(exc).lower() else "corrupt") from None


def _render(page, scale):
    width, height = page.get_size()
    if not (0 < width < 20_000 and 0 < height < 20_000):
        raise ValueError("oversized")
    scale = min(max(0.1, scale), 4, 3600 / max(width, height))
    bitmap = page.render(scale=scale, may_draw_forms=False)
    try:
        return bitmap.to_pil().copy()
    finally:
        bitmap.close()


def render_pdf(path, page=0, scale=1.3):
    with _pdf(safe_bytes(path)) as doc:
        return _render(doc[page], scale), len(doc)


def _pdf_chunks(data, ocr, lang, result):
    with _pdf(data) as doc:
        result["pages"] = len(doc)
        scans = 0
        for index in range(min(PAGES, len(doc))):
            page = doc[index]
            try:
                content = page.get_textpage()
                count = content.count_chars()
                text = content.get_text_range(0, min(TEXT_LIMIT + 1, count)) if count else ""
                if not text.strip():
                    if not ocr or scans >= 5:
                        result["truncated"] = True
                    else:
                        image = _render(page, 2.2)
                        if not index:
                            result["image_hash"] = _fingerprint(image)
                        text = _ocr(image, lang, result)
                        scans += 1
                yield text + "\n"
            finally:
                page.close()
        if len(doc) > PAGES:
            result["truncated"] = True


def _chunks(data, kind, ocr, lang, result):
    if kind in ("txt", "csv"):
        limit = TEXT_LIMIT * 4 + 4  # Four bytes per character, plus room for a BOM.
        partial = len(data) > limit
        yield _decode(data[:limit], partial=partial)
        if partial:
            result["truncated"] = True
    elif kind == "xml":
        yield from _xml_chunks(data)
    elif kind in ("docx", "xlsx", "xls"):
        yield from _office(data, kind)
    elif kind == "pdf":
        yield from _pdf_chunks(data, ocr, lang, result)
    elif kind in _IMAGES:
        image, multi = _image(data, kind)
        result["image_hash"] = _fingerprint(image)
        result["truncated"] = multi
        if ocr:
            yield _ocr(image, lang, result)


def extract(path, ocr=False, lang="rus+kaz+eng"):
    """Return text for transient use only, and safe error codes without caller data."""
    result = {"sha": "", "error": "", "text": ""}
    kind = Path(path).suffix.lower()[1:]
    if kind not in _SUPPORTED:
        result["error"] = "unsupported"
        return result
    try:
        data = safe_bytes(path)
        result["sha"] = hashlib.sha256(data).hexdigest()
        parts = []
        size = 0
        for chunk in _chunks(data, kind, ocr, lang, result):
            if parts:
                size += 1  # Separator inserted by join.
            if size < TEXT_LIMIT:
                parts.append(chunk[: TEXT_LIMIT - size])
            size += len(chunk)
            if size > TEXT_LIMIT:
                result["truncated"] = True
                break
        result["text"] = " ".join(parts).strip()
        if not result["text"] and kind not in _IMAGES and kind != "pdf":
            result["error"] = "empty"
    except Exception as exc:
        code = str(exc)
        known = {"oversized", "protected", "unsafe", "empty", "access", "ocr_failed"}
        result["error"] = code if code in known else "corrupt"
    return result
