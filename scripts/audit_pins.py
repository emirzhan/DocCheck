# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Check every exact pin including dependencies conditional on a different OS."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def pins():
    result = {}
    for filename in ("requirements.txt", "requirements-dev.txt"):
        for line in (ROOT / filename).read_text().splitlines():
            spec = line.partition(";")[0].strip()
            if not spec or spec == "-r requirements.txt" or spec.startswith("#"):
                continue
            name, eq, version = spec.partition("==")
            name = canonicalize_name(name)
            if not eq or not version or name in result:
                raise ValueError(f"Expected a unique exact pin: {spec}")
            result[name] = version
    return result


def evaluate(records, expected, root=ROOT):
    audited = {canonicalize_name(d["name"]): d.get("version") for d in records if not d.get("skip_reason")}
    if not expected or audited != expected or len(records) != len(expected):
        raise ValueError("Incomplete audit or version mismatch")
    findings = 0
    for entry in records:
        for issue in entry["vulns"]:
            findings += 1
            key = canonicalize_name(entry["name"]), entry["version"], issue["id"]
            print("Advisory:", *key, "Fixes:", issue["fix_versions"])
            if key != ("pillow", "13.0.0", "CVE-2026-137940") or issue["fix_versions"]:
                raise ValueError("Unresolved advisory or fixed package available")
            # This finding applies to the input wheel. Verify the distribution separately
            # in check_bundle and inventory, including the frozen executable's PYZ.
            for path in (root / "src").rglob("*.py"):
                if re.search(r"imagemath|_imagingmath", path.read_text("utf8"), re.I):
                    raise ValueError(f"Unsafe Pillow module referenced by {path.name}")
            spec = (root / "scripts/DocCheck.spec").read_text("utf8")
            if not all(f'"PIL.{mod}"' in spec.split("excludes=[", 1)[1].split("]", 1)[0]
                       for mod in ("ImageMath", "_imagingmath")):
                raise ValueError("Missing ImageMath exclusions")
            print("::warning::CVE-2026-137940 in the build wheel. ImageMath must be absent from all packages.")
    print(f"Checked {len(records)} pins across platforms, {findings} advisories")
    return findings


def main():
    expected = pins()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "all.txt"
        path.write_text("".join(f"{key}=={version}\n" for key, version in expected.items()))
        result = subprocess.run(
            [sys.executable, "-m", "pip_audit", "--disable-pip", "--no-deps", "--strict", "-r", str(path),
             "-f", "json", "--desc", "off"], stdout=subprocess.PIPE
        )
        findings = evaluate(json.loads(result.stdout)["dependencies"], expected)
        if result.returncode != int(bool(findings)):
            raise RuntimeError("Unexpected pip-audit status")


if __name__ == "__main__":
    main()
