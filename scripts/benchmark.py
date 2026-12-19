# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Measure offline TXT scans with a responsive Qt event loop in a separate process per size."""

import argparse
import json
import platform
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QCoreApplication, Qt, QTimer

from doccheck.engine import Classifier
from doccheck.exchange import export, report
from doccheck.store import Store

MONTH = "2026-11"
TYPES = ("Invoice", "Statement", "Receipt", "Order", "Contract")
INTERVAL = 16


def peak_mib():
    if sys.platform == "win32":
        import ctypes
        from ctypes.wintypes import DWORD, HANDLE

        class Counters(ctypes.Structure):
            _fields_ = [("cb", DWORD), ("faults", DWORD)] + [
                (f"size{i}", ctypes.c_size_t) for i in range(8)
            ]

        counters = Counters()
        process = ctypes.windll.kernel32.GetCurrentProcess
        process.restype = HANDLE
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            HANDLE(process()), ctypes.byref(counters), ctypes.sizeof(counters)
        ):
            raise ctypes.WinError()
        return counters.size0 / 2**20
    import resource

    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value / (2**20 if sys.platform == "darwin" else 1024)


def fixture(i):
    org = f"Customer{i % 100:03d}"
    rule = TYPES[i // 100 % len(TYPES)]
    return f"{org}_{rule}_{MONTH}_x{i:06d}.txt", f"{rule} for {org} in {MONTH}. Record x{i:06d}."


def timed(function):
    start = perf_counter()
    value = function()
    return perf_counter() - start, value


def scan(path):
    with closing(Store(path)) as store:
        return timed(store.scan)


def measure(root, size):
    app = QCoreApplication([])
    folder = root / "files"
    path = root / f"sample-{size}.sqlite"
    with closing(Store(path)) as store:
        store.create("Sample", MONTH)
        store.save("org", [{"name": f"Customer{i:03d}"} for i in range(100)])
        store.save("rule", [{"name": rule, "maximum": size} for rule in TYPES])
        store.source([folder])
    ticks = [perf_counter()]
    timer = QTimer()
    timer.setTimerType(Qt.PreciseTimer)
    with ThreadPoolExecutor(max_workers=1) as executor:
        job = executor.submit(scan, path)

        def tick():
            ticks.append(perf_counter())
            if job.done():
                app.quit()

        timer.timeout.connect(tick)
        timer.start(INTERVAL)
        app.exec()
        timer.stop()
        seconds, counts = job.result()
    if counts != (size, size):
        raise RuntimeError(f"Scan mismatch {counts}")
    gaps = [1000 * (b - a) for a, b in zip(ticks, ticks[1:])]
    repeat, counts = scan(path)
    if counts != (size, 0):
        raise RuntimeError(f"Unexpected cache miss {counts}")
    with closing(Store(path)) as store:
        classifier = Classifier(store.items("org"), store.items("rule"), MONTH)
        elapsed = 0
        for i in range(size):
            name, text = fixture(i)
            file = str(folder / name)
            data = {"text": text}
            start = perf_counter()
            result = classifier.classify(file, data)
            elapsed += perf_counter() - start
            if result["status"] != "received":
                raise RuntimeError(result["status"])

        load, (cells, docs) = timed(store.snapshot)
        if len(docs) != size or sum(cell["count"] for cell in cells) != size:
            raise RuntimeError("Matrix mismatch")

        def find():
            return [row for row in docs if "customer099" in row["path"].casefold()]

        searches = []
        for _ in range(7):
            duration, hits = timed(find)
            if len(hits) != size // 100:
                raise RuntimeError("Search mismatch")
            searches.append(1000 * duration)

        def write_matrix():
            export(root / "matrix.xlsx", *report("overall", cells, docs))

        def write_register():
            rows = [[d["organization"], d["name"], d["period"], d["path"]] for d in docs]
            export(root / "files.csv", "Files", ["Organization", "Type", "Month", "Path"], rows)

        xlsx, _ = timed(write_matrix)
        csv_time, _ = timed(write_register)
        results = dict(
            n=size,
            scan_s=seconds,
            repeat_s=repeat,
            classify_s=elapsed,
            snapshot_s=load,
            search_ms=median(searches),
            xlsx_s=xlsx,
            csv_s=csv_time,
            peak_mib=peak_mib(),
            ticks=len(gaps),
            tick_median_ms=median(gaps),
            tick_max_ms=max(gaps),
        )
        print(json.dumps({key: round(value, 5) for key, value in results.items()}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 1000, 10000, 50000, 100000])
    parser.add_argument("--child", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if min(args.sizes) < 100:
        parser.error("Minimum sample size is 100")
    if args.child:
        measure(args.child, args.sizes[0])
        return
    scratch = ROOT / ".scratch"
    scratch.mkdir(exist_ok=True)
    if scratch.resolve().parent != ROOT:
        raise ValueError("Unsafe scratch directory")
    print(
        platform.platform(),
        platform.machine(),
        platform.python_version(),
        sqlite3.sqlite_version,
        flush=True,
    )
    with TemporaryDirectory(dir=scratch, prefix="bench-") as temp:
        folder = Path(temp) / "files"
        folder.mkdir()
        previous = 0
        for size in sorted(set(args.sizes)):
            for i in range(previous, size):
                filename, content = fixture(i)
                (folder / filename).write_text(content, encoding="utf-8")
            subprocess.run([sys.executable, __file__, "--child", temp, "--sizes", str(size)], check=True)
            previous = size


if __name__ == "__main__":
    main()
