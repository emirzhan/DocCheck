# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Fictional records and files for the guided first run."""

from .store import presets


def generate(store, lang):
    name = {"ru": "Пример", "kk": "Мысал", "en": "Sample"}[lang]
    names = {n for n, m, p in store.projects()}
    i = 1
    while f"{name} {i}" in names:
        i += 1
    store.create(f"{name} {i}", "2026-11")
    rules = presets(lang)[0]["rules"]
    for i, r in enumerate(rules):
        r["deadline"] = f"2026-12-{21 + i}"
    store.save("rule", rules)
    companies = ["Альфа", "Орбита", "Дала", "Север", "Самал", "Меридиан"]
    store.save(
        "org",
        [
            dict(name="ТОО «" + c + "»", short=c, email=f"demo{j}@example.invalid")
            for j, c in enumerate(companies)
        ],
    )
    root = store.path.parent / "samples" / str(store.pid)
    root.mkdir(parents=True, exist_ok=False)
    for j, company in enumerate(companies):
        folder = root / company
        folder.mkdir()
        for k, r in enumerate(rules):
            if k >= [4, 5, 3, 5, 4, 2][j]:
                continue
            period = "2026-10" if j == 0 and k == 3 else "2026-11"
            n = r["name"]
            if j == 2 and k == 1:
                period = ""
            path = folder / f"{n} {period} {company}.txt"
            path.write_text(f"{company}\n{n}\n{period}\nDC-{j}-{k}", encoding="utf8")
            if j == 0 and k == 2:
                (folder / f"{n} {period} copy.txt").write_bytes(path.read_bytes())
    store.source([root])
    store.scan()
