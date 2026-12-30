# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Integration tests for a real local SQLite project and temporary documents."""

import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from doccheck.engine import duplicates
from doccheck.store import Store, limits, matrix, totals

MONTH = "2026-11"
ORG = {"name": "KvarcDemo", "bin": "000000000071", "owner": "Team 2"}
RULE = {"name": "Statement"}
BODY = "KvarcDemo Statement 2026-11. Unique marker XX94"


@pytest.fixture
def project(tmp_path):
    with closing(Store(tmp_path / "local.sqlite")) as store:
        store.create("Demo", MONTH)
        store.save("org", [ORG])
        store.save("rule", [RULE])
        root = tmp_path / "files"
        root.mkdir()
        store.source([root])
        yield store


def put(project, filename="file.txt", content=BODY):
    path = Path(project.sources()[0]) / filename
    path.write_text(content, encoding="utf8")
    return str(path)


def cell(project):
    cells, _ = project.snapshot()
    assert len(cells) == 1
    return cells[0]


def test_first_run_and_restart(tmp_path):
    db = tmp_path / "restart.sqlite"
    with closing(Store(db)) as first:
        assert not first.projects() and not first.pid
        assert first.db.execute("PRAGMA user_version").fetchone()[0] == 1
        pid = first.create("Локальный проект", MONTH)
        first.save("org", [ORG])
        first.set("theme", "dark")
        first.set("lang", "kk")
    with closing(Store(db)) as second:
        assert second.pid == pid and second.month == MONTH
        assert second.get("lang") == "kk" and second.get("theme") == "dark"
        assert second.items("org")[0]["bin"] == ORG["bin"]
        assert second.history()[0][1] == "org"


def test_repeated_import_and_archive(project):
    with pytest.raises(sqlite3.IntegrityError):
        project.save("org", [{"name": "uncommitted"}, ORG])
    assert len(project.items("org")) == 1
    for _ in range(2):
        project.save("org", [{"name": "New display", "bin": ORG["bin"]}], update=True)
    (org,) = project.items("org")
    assert org["owner"] == ORG["owner"] and org["name"] == "New display"
    project.save("org", [org | {"archived": True}])
    assert not project.items("org") and not project.snapshot()[0]
    (archived,) = project.items("org", True)
    project.save("org", [archived | {"archived": False}])
    assert len(project.items("org")) == 1
    assert totals(project.snapshot()[0]) == (0, 1, 0)


def test_template_and_validation(project):
    project.save("template", [dict(name="Example", rules=[RULE])])
    assert project.items("template")[0]["rules"][0]["required"] is True
    for bad in [
        {"name": " ", "rules": [RULE]},
        {"name": "Broken", "rules": []},
        {"name": "Bad", "rules": [RULE | {"frequency": "sometimes"}]},
    ]:
        with pytest.raises(ValueError):
            project.save("template", [bad])
    with pytest.raises(ValueError):
        project.save("rule", [{"name": "Additional"}, {"name": "Invalid", "minimum": 2, "maximum": 1}])
    assert len(project.items("rule")) == 1


def test_cache_and_source_changes(project):
    path = put(project)
    project.source([project.sources()[0], path])
    assert project.scan() == (1, 1) and cell(project)["complete"]
    assert project.scan() == (1, 0)
    put(project, "new.txt", "Unknown")
    assert project.scan() == (2, 1)
    put(project, content=BODY.replace(MONTH, "October 2026"))
    assert project.scan() == (2, 1)
    assert cell(project)["status"] == "wrong_period"
    project.set("ocr", True)
    assert project.scan() == (2, 2)
    project.save("rule", [project.items("rule")[0] | {"keywords": "Alternative"}])
    assert project.scan() == (2, 2)
    assert project.scan() == (2, 0)
    project.source([path], remove=True)
    Path(path).unlink()
    assert project.scan() == (1, 0) and len(project.documents()) == 1
    project.source(project.sources(), remove=True)
    assert project.scan() == (0, 0) and not project.documents()


def test_same_basename_different_bytes_and_two_companies_in_one_folder(project):
    project.save("org", [{"name": "OrionDemo"}])
    root = Path(project.sources()[0])
    for n, org in enumerate(("KvarcDemo", "OrionDemo")):
        folder = root / f"batch{n}"
        folder.mkdir()
        (folder / "statement.txt").write_text(f"{org} Statement {MONTH} series {n}", encoding="utf8")
    assert project.scan() == (2, 2)
    cells, docs = project.snapshot()
    assert not any(d["duplicate_of"] for d in docs)
    assert len({d["sha"] for d in docs}) == 2 and totals(cells) == (2, 2, 100)
    (root / "batch0" / "extra.txt").write_text(f"OrionDemo Statement {MONTH} another", encoding="utf8")
    assert project.scan() == (3, 1)
    assert len({d["org"] for d in project.documents() if "batch0" in d["path"]}) == 2


def test_body_not_persisted(project):
    put(project)
    project.scan()
    (d,) = project.documents()
    assert d["status"] == "received" and "text" not in d
    assert "Unique marker XX94" not in "\n".join(project.db.iterdump())
    assert "KvarcDemo" not in str(project.history())


def test_cancel_keeps_old_snapshot(project):
    put(project)
    project.scan()
    before = project.snapshot()
    events = project.history()
    put(project, content="Changed contents")
    put(project, "new.txt", BODY)
    assert project.scan(progress=lambda n: n < 1) is None
    assert project.snapshot() == before and project.history() == events
    assert project.scan() == (2, 2)


def test_cancel_during_write_rolls_back_snapshot_and_history(project):
    put(project)
    project.scan()
    before, events = project.snapshot(), project.history()
    put(project, "added.txt", "New contents")
    assert project.scan(progress=lambda n: not project.db.in_transaction) is None
    assert not project.db.in_transaction
    assert project.snapshot() == before and project.history() == events
    assert project.scan() == (2, 1)


def test_write_rollback(project):
    put(project)
    project.scan()
    before = project.snapshot()
    project.db.execute(
        "CREATE TEMP TRIGGER fail_scan BEFORE INSERT ON document "
        "BEGIN SELECT RAISE(ABORT,'synthetic failure'); END;"
    )
    put(project, content="A changed document")
    with pytest.raises(sqlite3.IntegrityError):
        project.scan()
    assert project.snapshot() == before


def test_recover_after_uncommitted_close(tmp_path):
    path = tmp_path / "recover.sqlite"
    with closing(Store(path)) as first:
        first.create("Preserved", MONTH)
        first.db.execute("DELETE FROM period")
        assert first.db.in_transaction
    with closing(Store(path)) as next_run:
        assert next_run.month == MONTH and next_run.projects()[0][0] == "Preserved"
        assert next_run.db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_manual_decisions(project):
    path = put(project, content="Unknown text")
    project.scan()
    oid, rid = project.items("org")[0]["id"], project.items("rule")[0]["id"]
    with pytest.raises(ValueError):
        project.decide(path, None, None, True)
    project.decide(path, oid, rid, True)
    assert cell(project)["status"] == "manual"
    project.scan(force=True)
    assert cell(project)["complete"] and project.documents()[0]["status"] == "manual"
    project.decide(path, oid, rid, False)
    assert not cell(project)["complete"]
    project.scan(force=True)
    assert project.documents()[0]["status"] == "rejected"
    put(project)
    project.scan()
    assert project.documents()[0]["status"] == "received"


def test_corrupt_file_cannot_be_accepted(project):
    path = put(project, "broken.pdf", "bad header")
    project.scan()
    assert project.documents()[0]["status"] == "error"
    with pytest.raises(ValueError):
        project.decide(path, project.items("org")[0]["id"], project.items("rule")[0]["id"], True)
    assert not cell(project)["complete"]


def test_manual_copy_replaces_rejected_original(project):
    first = put(project, "a.txt")
    second = put(project, "b.txt")
    project.scan()
    oid, rid = cell(project)["org"], cell(project)["rule"]
    assert cell(project)["count"] == 1
    project.decide(first, oid, rid, False)
    project.decide(second, oid, rid, True)
    assert cell(project)["count"] == 1
    assert cell(project)["status"] == "manual"
    project.scan(force=True)
    assert cell(project)["count"] == 1


def test_period_and_project_isolation(project):
    put(project)
    project.scan()
    old = project.pid
    project.create("Demo", "2026-12", new=False)
    assert not project.sources() and not project.documents()
    assert totals(project.snapshot(all_periods=True)[0]) == (1, 2, 50)
    project.create("Independent", MONTH)
    assert not project.items("org") and project.snapshot(all_periods=True) == ([], [])
    project.switch(old)
    assert cell(project)["complete"]


@pytest.mark.parametrize("password", ["", "демо 73!"])
def test_backup_transfer_and_restore(project, tmp_path, password):
    put(project)
    project.scan()
    project.set("watch", True)
    project.set("theme", "light")
    path = tmp_path / "transfer.dcbackup"
    baseline = project.snapshot()
    project.backup(path, password)
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["doccheck.sqlite"]
        assert bool(z.infolist()[0].flag_bits & 1) == bool(password)
    with closing(Store(tmp_path / "other.sqlite")) as target:
        target.create("Old workspace", "2025-01")
        if password:
            with pytest.raises(RuntimeError):
                target.restore(path, "wrong")
            assert target.month == "2025-01"
        target.restore(path, password)
        assert target.month == MONTH and target.snapshot() == baseline
        assert target.get("theme") == "light" and not target.get("watch")
        assert target.scan() == (1, 0)


def test_backup_never_replaces_live_database(project):
    with pytest.raises(ValueError, match="unsafe"):
        project.backup(project.path)
    with closing(Store(project.path)) as reopened:
        assert reopened.projects() == project.projects()


def test_ambiguous_backup_rejected_before_replace(project, tmp_path):
    path = tmp_path / "ambiguous.dcbackup"
    with closing(Store(tmp_path / "other.sqlite")) as other:
        other.create("Other", "2026-01")
        other.backup(path)
    with zipfile.ZipFile(path, "a") as z:
        with pytest.warns(UserWarning, match="Duplicate name"):
            z.writestr("doccheck.sqlite", project.db.serialize())
    with pytest.raises(ValueError, match="corrupt"):
        project.restore(path)
    assert project.projects()[0][:2] == ("Demo", MONTH)


@pytest.mark.parametrize("bad", ["schema", "version", "current", "month", "item", "document", "scale"])
def test_reject_bad_backup_before_replace(project, tmp_path, bad):
    path = tmp_path / "bad.dcbackup"
    with closing(Store(tmp_path / "external.sqlite")) as external:
        external.create("Untrusted", "2024-03")
        if bad == "schema":
            external.db.execute("CREATE TABLE foreign_content(id INTEGER)")
        elif bad == "version":
            external.db.execute("PRAGMA user_version=99")
        elif bad == "current":
            external.set("current", 999)
        elif bad == "month":
            external.db.execute("UPDATE period SET month='2024-13'")
        elif bad == "item":
            external.save("org", [ORG])
            external.db.execute("UPDATE item SET data='[1]'")
        elif bad == "document":
            external.db.execute(
                "INSERT INTO document VALUES(?, 'one.txt', '1', NULL, NULL, NULL, 'error', ?)",
                (external.pid, '{"flags":null}'),
            )
        elif bad == "scale":
            external.set("scale", "100")
        external.db.commit()
        external.backup(path)
    with pytest.raises(ValueError):
        project.restore(path)
    assert project.projects()[0][:2] == ("Demo", MONTH)


@pytest.mark.parametrize(
    ("frequency", "month", "count"),
    [
        ("daily", "2024-02", 29),
        ("weekly", "2026-11", 5),
        ("monthly", "2026-11", 1),
        ("quarterly", "2026-11", 0),
        ("quarterly", "2026-12", 1),
        ("yearly", "2026-12", 1),
        ("yearly", "2026-08", 0),
        ("once", "2026-12", 1),
        ("once", "2026-11", 0),
        ("custom", "2026-12", 1),
        ("custom", "2026-01", 0),
    ],
)
def test_schedule(frequency, month, count):
    rule = dict(
        frequency=frequency, schedule="2026-11, 2026-12", deadline="2026-12-29", minimum=2, maximum=3
    )
    assert limits(rule, month) == (count * 2, count * 3)


@pytest.mark.parametrize("status", ["review", "wrong_period", "wrong_org", "expired", "error", "rejected"])
def test_not_accepted(status):
    docs = [dict(org=1, rule=2, status=status, path="a", flags=[status])]
    cells = matrix([ORG | {"id": 1}], [RULE | {"id": 2}], docs, MONTH)
    assert not cells[0]["complete"] and cells[0]["status"] == status
    assert totals(cells) == (0, 1, 0)


def test_required_counts_and_duplicates():
    orgs = [ORG | {"id": 1}]
    required = RULE | {"id": 2, "minimum": 2, "maximum": 3}
    optional = dict(id=3, name="Bonus", required=False)
    assert totals(matrix(orgs, [optional], [], MONTH)) == (0, 0, None)
    assert totals(matrix(orgs, [], [], MONTH)) == (0, 0, None)
    docs = [dict(org=1, rule=2, path=p, status="received", sha="equal", flags=[]) for p in ("a", "b")]
    duplicates(docs)
    cells = matrix(orgs, [required, optional], docs, MONTH)
    assert cells[0]["count"] == 1 and cells[1]["status"] == "na"
    assert totals(cells) == (0, 1, 0)
    docs.append(dict(org=1, rule=2, path="c", status="expiring", sha="new", flags=["expiring"]))
    cells = matrix(orgs, [required, optional], docs, MONTH)
    assert totals(cells) == (1, 1, 100) and cells[0]["status"] == "expiring"
    docs[2]["flags"].append("possible")
    assert totals(matrix(orgs, [required], docs, MONTH)) == (0, 1, 0)
    docs[2]["status"] = "manual"
    assert totals(matrix(orgs, [required], docs, MONTH)) == (1, 1, 100)
