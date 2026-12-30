# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Regression cases for release packaging. Never run an installer from pytest."""

import sys
from pathlib import Path

import pytest

from doccheck import BUILD_VERSION, ROOT, VERSION

sys.path.insert(0, str(ROOT / "scripts"))
from audit_pins import evaluate, pins
from inventory import REFERENCE, audit, validate_tree


def test_pin_audit_covers_all_platforms():
    assert {"pillow", "tesserocr", "macholib", "pyside6-essentials", "pytest"} <= pins().keys()
    with pytest.raises(ValueError, match="Incomplete"):
        evaluate([], pins())


def test_pillow_advisory_requires_absent_modules_and_no_available_fix(tmp_path):
    issue = {"id": "CVE-2026-137940", "fix_versions": []}
    record = {"name": "Pillow", "version": "13.0.0", "vulns": [issue]}
    expected = {"pillow": record["version"]}
    (tmp_path / "src").mkdir()
    (tmp_path / "scripts").mkdir()
    spec = tmp_path / "scripts/DocCheck.spec"
    spec.write_text('excludes=["PIL.ImageMath", "PIL._imagingmath"]')
    assert evaluate([record], expected, tmp_path) == 1
    spec.write_text("excludes=[]")
    with pytest.raises(ValueError, match="exclusions"):
        evaluate([record], expected, tmp_path)
    (tmp_path / "src/main.py").write_text("from PIL import ImageMath")
    with pytest.raises(ValueError, match="Unsafe"):
        evaluate([record], expected, tmp_path)
    issue["fix_versions"] = ["next"]
    with pytest.raises(ValueError, match="fixed"):
        evaluate([record], expected, tmp_path)
    issue.update(id="unknown", fix_versions=[])
    with pytest.raises(ValueError, match="Unresolved"):
        evaluate([record], expected, tmp_path)


def test_identity():
    assert VERSION == BUILD_VERSION
    assert f"DocCheck v{VERSION}" in (ROOT / "docs/release.md").read_text(encoding="utf8")
    assert REFERENCE in (ROOT / "COPYRIGHT.md").read_text(encoding="utf8")


def test_no_unaccounted_files(tmp_path):
    left, right = tmp_path / "staged", tmp_path / "installed"
    for folder in (left, right):
        folder.mkdir()
        (folder / "app").write_bytes(b"first")
    (right / "portable.flag").touch()
    validate_tree(left, right, {"portable.flag"})
    with pytest.raises(ValueError, match="portable.flag"):
        validate_tree(left, right)
    (right / "app").write_bytes(b"second")
    with pytest.raises(ValueError, match="app"):
        validate_tree(left, right, {"portable.flag"})


@pytest.mark.parametrize("name", [
    "user.sqlite", "trace.pdb", "libreadline.so.8", "ucrtbase.dll", ".env",
    "_imagingmath.cp313-win_amd64.pyd", "_imagingmath.cpython-313-darwin.so", "ImageMath.py",
])
def test_exclusions(tmp_path, name):
    target = tmp_path / name
    target.touch()
    with pytest.raises(ValueError, match="Unexpected"):
        audit(target)


def test_embedded_data(tmp_path):
    path = tmp_path / "library"
    # A key parser's format string must not count as an embedded key.
    header = b"-----BEGIN PRIVATE KEY-----"
    path.write_bytes(header + b"\x00")
    audit(path)
    for body in (header + b"\n" + b"A" * 48, b"libreadline.so.8", b"FUN" b"RL", b"ghp_" + b"x" * 36,
                 b"Poly" b"Form-Internal-Use"):
        path.write_bytes(body)
        with pytest.raises(ValueError, match="Credential"):
            audit(path)


def test_upgrade_manifest_scope():
    lines = (ROOT / "scripts/windows-obsolete.txt").read_text(encoding="utf8").splitlines()
    assert lines and len(lines) == len(set(lines))
    for item in lines:
        assert item.startswith("_internal/") and ".." not in Path(item).parts
        assert not set(item) & set('*?:$"\\')
        assert not item.endswith((".sqlite", ".db", ".dcbackup"))
