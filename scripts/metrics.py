# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Reproduce a small, manually labeled evaluation of matching on text excerpts."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from doccheck.engine import Classifier
from doccheck.store import presets

# Each label is (customer index, type index). None means do not auto-accept.
DEVELOPMENT = [
    ("a.txt", "Альфа Банковская выписка за ноябрь 2026", (1, 1)),
    ("b.txt", "Бета Банк көшірмесі Қараша 2026", (2, 1)),
    ("c.txt", "Альфа ЭСФ 2026-11", (1, 2)),
    ("d.txt", "Бета товарная накладная 2026-11", (2, 4)),
    ("e.txt", "Альфа выписка 2026-10", None),
    ("f.txt", "Альфа выписка 31.11.2026", None),
    ("g.txt", "Альфа выписка ноябрь", None),
    ("Бета/h.txt", "Альфа банковская выписка за ноябрь 2026", None),
    ("i.txt", "Банк көшірмесі 2026-11", None),
    ("j.txt", "Альфа 2026-11", None),
]

# Fixed after the matching rules were written. These examples must not be used for tuning.
HOLDOUT = [
    ("bundle-a.txt", "KumirDemo Bank statement for December 2027", (1, 1)),
    ("bundle-b.txt", "ZetaDemo — Electronic invoice, 2027/12/08", (2, 2)),
    ("bundle-c.txt", "ZetaDemo | Work completion certificate | Dec. 2027", (2, 3)),
    ("bundle-d.txt", "Жүкқұжат. KumirDemo 2027 жылғы желтоқсан", (1, 4)),
    ("bundle-e.txt", "KumirDemo — Жалақы тізілімі, желтоқсан 2027", (1, 5)),
    ("bundle-f.txt", "Реестр заработной платы ZetaDemo с 01.12.2027 по 31.12.2027", (2, 5)),
    ("bundle-g.txt", "ТОО KumirDemo, электронная счёт-фактура за декабрь 2027 г.", (1, 2)),
    ("bundle-h.txt", "Счёт-фактура. ZetaDemo. Отчётный месяц 12.2027", (2, 2)),
    ("bundle-i.txt", "KumirDemo, ЭСФ. 2027 ж. 12 ай", (1, 2)),
    ("bundle-j.txt", "Товарная накладная, Кумир-Демо. 12/2027", (1, 4)),
    ("bundle-k.txt", "ZetaDemo, Delivery note, December 28, 2027", (2, 4)),
    ("bundle-l.txt", "KumirDemo. Перечень зарплат сотрудников за декабрь 2027 года", (1, 5)),
    ("ZetaDemo/m.txt", "Акт выполненных работ. Декабрь 2027 года", (2, 3)),
    ("KumirDemo/n.txt", "Электрондық шот-фактура. Желтоқсан 2027", (1, 2)),
    ("ZetaDemo/o.txt", "Клиент ZetaDemo. Банк көшірмесі. 2027-12-12", (2, 1)),
    ("p.txt", "KumirDemo. Electronic invoice. Fiscal year 2027", None),
    ("2027-12/q.txt", "KumirDemo. Жалақы тізілімі за ноябрь 2027 г.", None),
    ("r.txt", "Payroll register ZetaDemo / December 2028", None),
    ("s.txt", "ZetaDemo invoice 30.12.2027. BIN 999999999999", None),
    ("t.txt", "Delivery note, 2027-12-31, unidentified sender", None),
    ("u.txt", "KumirDemo Акт выполненных работ ZetaDemo 12/2027", None),
    ("v.txt", "ZetaDemo invoice dated December 32, 2027", None),
    ("w.txt", "ZetaDemo Жалақы тізілімі, желтоқсан", None),
    ("x.txt", "KumirDemo budget forecast, December 2027", None),
    ("y.txt", "KumirDemo bank statement 12-2027 expires 2000-01-01", None),
    ("z.txt", "ZetaDemo, December 2027, invoice and delivery note", None),
]


def evaluate(cases, clients, period):
    rules = [dict(rule, id=i) for i, rule in enumerate(presets("ru")[0]["rules"], 1)]
    orgs = [dict(id=i, name=name, short=alias) for i, (name, alias) in enumerate(clients, 1)]
    classifier = Classifier(orgs, rules, period)
    tp = fp = fn = manual = 0
    errors = []
    for file, text, expected in cases:
        row = classifier.classify(file, {"text": text})
        accepted = row["status"] in ("received", "expiring")
        prediction = (row["org"], row["rule"]) if accepted else None
        tp += accepted and prediction == expected
        fp += accepted and prediction != expected
        fn += expected is not None and prediction != expected
        manual += row["status"] == "review"
        if prediction != expected:
            errors.append([file, row["status"]])
    return dict(
        n=len(cases),
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
        review=manual,
        review_fraction=manual / len(cases),
        errors=errors,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            {
                "development": evaluate(DEVELOPMENT, [("Альфа", ""), ("Бета", "")], "2026-11"),
                "holdout": evaluate(HOLDOUT, [("KumirDemo", "Кумир-Демо"), ("ZetaDemo", "")], "2027-12"),
            },
            indent=2,
        )
    )
