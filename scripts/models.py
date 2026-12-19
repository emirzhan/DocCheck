# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Fetch pinned language packs for a build. Never imported by the app."""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0"
MODELS = {
    "eng": "7D4322BD2A7749724879683FC3912CB542F19906C83BCC1A52132556427170B2",
    "rus": "E16E5E036CCE1D9EC2B00063CF8B54472625B9E14D893A169E2B0DEDEB4DF225",
    "kaz": "FCC01EED3815A42B9C6321C4C9D3606F39B166CBF95ADE98B7D8D12063EAE53D",
    "osd": "9CF5D576FCC47564F11265841E5CA839001E7E6F38FF7F7AACF46D15A96B00FF",
}


def fetch(destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    for language, digest in MODELS.items():
        target = destination / f"{language}.traineddata"
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest().upper() == digest:
            continue
        with urllib.request.urlopen(f"{URL}/{target.name}", timeout=60) as response:
            data = response.read(20 * 1024**2)
        if hashlib.sha256(data).hexdigest().upper() != digest:
            raise ValueError(f"Invalid model digest for {language}")
        target.write_bytes(data)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
