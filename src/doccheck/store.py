# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Project storage, incremental scans and requirement-level accounting."""

import calendar
import hashlib
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path

import pyzipper
import regex

from . import ROOT, VERSION

SCHEMA = """
CREATE TABLE workspace(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
CREATE TABLE period(id INTEGER PRIMARY KEY,workspace INTEGER REFERENCES workspace,month TEXT NOT NULL,UNIQUE(workspace,month));
CREATE TABLE setting(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE item(id INTEGER PRIMARY KEY,workspace INTEGER REFERENCES workspace,kind TEXT NOT NULL,
    key TEXT NOT NULL,data TEXT NOT NULL CHECK(json_valid(data)), UNIQUE(workspace,kind,key));
CREATE TABLE source(period INTEGER REFERENCES period,path TEXT NOT NULL,PRIMARY KEY(period,path));
CREATE TABLE document(period INTEGER REFERENCES period,path TEXT NOT NULL, stamp TEXT NOT NULL,
    org INTEGER REFERENCES item,rule INTEGER REFERENCES item,sha TEXT,status TEXT NOT NULL,
    data TEXT NOT NULL CHECK(json_valid(data)),PRIMARY KEY(period,path));
CREATE INDEX matched ON document(period,org,rule);
CREATE INDEX digest ON document(sha);
CREATE TABLE event(id INTEGER PRIMARY KEY,period INTEGER REFERENCES period,
    created TEXT DEFAULT(datetime('now','localtime')),action TEXT,detail TEXT);
PRAGMA user_version=1;
"""
ORG = "name short bin reg country contact email phone owner folder group comment extra".split()
RULE = "name category required formats aliases keywords pattern frequency schedule deadline validity minimum maximum check owner comment".split()
FREQ = "monthly daily weekly quarterly yearly once custom".split()
DEFAULT = {"required": True, "minimum": 1, "maximum": 1, "validity": 0, "frequency": "monthly"}
ACCEPT = {"received", "expiring", "manual"}


def dump(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True)


def validate(kind, d):
    if not isinstance(d, dict) or not str(d.get("name", "")).strip():
        raise ValueError("name")
    if kind == "template":
        if not isinstance(d["rules"], list) or not d["rules"]:
            raise ValueError("rules")
        return dict(name=str(d["name"]), rules=[validate("rule", x) for x in d["rules"]])
    fields = ORG if kind == "org" else RULE
    r = {k: str(d.get(k, "") or "").strip() for k in fields}
    if kind == "rule":
        for k, v in DEFAULT.items():
            r[k] = type(v)(d.get(k, v))
        if r["minimum"] < 1 or r["maximum"] < r["minimum"] or r["validity"] < 0:
            raise ValueError("minimum")
        if r["frequency"] not in FREQ:
            raise ValueError("frequency")
        if r["deadline"]:
            date.fromisoformat(r["deadline"])
        if r["frequency"] == "custom":
            for month in r["schedule"].split(","):
                date.fromisoformat(month.strip() + "-01")
        for field in ("pattern", "check"):
            if r[field]:
                regex.compile(r[field])
    return r


def value_key(kind, data):
    if kind == "org" and data.get("bin"):
        return "bin:" + data["bin"]
    return "name:" + data["name"].casefold()


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(path, timeout=10)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self.db.executescript("BEGIN;" + SCHEMA + "COMMIT;")
        elif version != 1:
            raise ValueError("version")
        self.pid = self.get("current")
        self.load_period()

    def close(self):
        self.db.close()

    def load_period(self):
        if self.pid:
            self.wid, self.month = self.db.execute(
                "SELECT workspace,month FROM period WHERE id=?", (self.pid,)
            ).fetchone()
        else:
            self.wid, self.month = None, date.today().isoformat()[:7]

    def get(self, key, fallback=None):
        row = self.db.execute("SELECT value FROM setting WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else fallback

    def set(self, key, val):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO setting VALUES(?,?)", (key, dump(val)))

    def projects(self):
        return list(
            self.db.execute(
                "SELECT w.name,p.month,p.id FROM period p JOIN workspace w ON w.id=p.workspace ORDER BY w.name,p.month DESC"
            )
        )

    def create(self, name, month, new=True):
        if not name.strip():
            raise ValueError("name")
        date.fromisoformat(month + "-01")
        with self.db:
            w = (
                self.db.execute("INSERT INTO workspace(name) VALUES(?)", (name.strip(),)).lastrowid
                if new
                else self.wid
            )
            pid = self.db.execute("INSERT INTO period(workspace,month) VALUES(?,?)", (w, month)).lastrowid
        self.switch(pid)
        return pid

    def switch(self, pid):
        self.pid = pid
        self.load_period()
        self.set("current", pid)

    def log(self, action, detail=""):
        self.db.execute(
            "INSERT INTO event(period,action,detail) VALUES(?,?,?)", (self.pid, action, str(detail))
        )

    def history(self):
        return self.db.execute(
            "SELECT created,action,detail FROM event WHERE period=? ORDER BY id DESC", (self.pid,)
        ).fetchall()

    def items(self, kind, all_items=False):
        rows = self.db.execute(
            "SELECT id,data FROM item WHERE workspace=? AND kind=? ORDER BY id", (self.wid, kind)
        )
        return [
            dict(d, id=i) for i, s in rows if (d := json.loads(s)) and (all_items or not d.get("archived"))
        ]

    def save(self, kind, rows, update=False):
        changed = 0
        with self.db:
            for row in rows:
                data = validate(kind, row)
                key = value_key(kind, data)
                rid = row.get("id")
                if not rid and update:
                    old = self.db.execute(
                        "SELECT id,data FROM item WHERE workspace=? AND kind=? AND key=?",
                        (self.wid, kind, key),
                    ).fetchone()
                    if old:
                        rid = old[0]
                        previous = json.loads(old[1])
                        data = {**previous, **{k: v for k, v in data.items() if k in row}}
                        data = validate(kind, data) | {"archived": previous.get("archived", False)}
                if "archived" in row:
                    data["archived"] = bool(row["archived"])
                if rid:
                    self.db.execute(
                        "UPDATE item SET key=?,data=? WHERE id=? AND workspace=? AND kind=?",
                        (key, dump(data), rid, self.wid, kind),
                    )
                else:
                    self.db.execute(
                        "INSERT INTO item(workspace,kind,key,data) VALUES(?,?,?,?)",
                        (self.wid, kind, key, dump(data)),
                    )
                changed += 1
            self.log(kind, changed)
        return changed

    def sources(self):
        return [
            r[0]
            for r in self.db.execute("SELECT path FROM source WHERE period=? ORDER BY path", (self.pid,))
        ]

    def source(self, paths, remove=False):
        sql = (
            "DELETE FROM source WHERE period=? AND path=?"
            if remove
            else "INSERT OR IGNORE INTO source VALUES(?,?)"
        )
        with self.db:
            self.db.executemany(sql, [(self.pid, str(Path(p))) for p in paths])
            self.log("remove" if remove else "add", len(paths))

    def documents(self, pid=None):
        pid = pid or self.pid
        names = {d["id"]: d["name"] for k in ("org", "rule") for d in self.items(k, True)}
        rows = self.db.execute(
            "SELECT path,org,rule,status,data FROM document WHERE period=? ORDER BY path", (pid,)
        )
        return [
            dict(
                json.loads(s),
                path=p,
                org=o,
                rule=r,
                status=st,
                organization=names.get(o, ""),
                name=names.get(r, ""),
            )
            for p, o, r, st, s in rows
        ]

    def decide(self, path, org, rule, accept):
        if accept and (not org or not rule):
            raise ValueError("review")
        with self.db:
            row = self.db.execute(
                "SELECT data FROM document WHERE period=? AND path=?", (self.pid, path)
            ).fetchone()
            d = json.loads(row[0])
            if accept and d.get("error"):
                raise ValueError("error")
            status = "manual" if accept else "rejected"
            d["decision"] = status
            self.db.execute(
                "UPDATE document SET org=?,rule=?,status=?,data=? WHERE period=? AND path=?",
                (org, rule, status, dump(d), self.pid, path),
            )
            if d.get("duplicate_of") or d.get("sha"):
                from .engine import duplicates

                records = self.documents()
                before = {r["path"]: (tuple(r["flags"]), r.get("duplicate_of")) for r in records}
                duplicates(records)
                for r in records:
                    if before[r["path"]] != (tuple(r["flags"]), r.get("duplicate_of")):
                        self.db.execute(
                            "UPDATE document SET data=json_set(data,'$.flags',json(?),'$.duplicate_of',?) WHERE period=? AND path=?",
                            (dump(r["flags"]), r["duplicate_of"], self.pid, r["path"]),
                        )
            self.log(status, d.get("sha", "")[:12])

    def scan(self, progress=lambda n: True, force=False):
        from .engine import Classifier, duplicates, extract, walk

        orgs, rules = self.items("org"), self.items("rule")
        ocr = self.get("ocr", False)
        lang = self.get("ocr_lang", "rus+kaz+eng")
        fingerprint = hashlib.sha256(
            dump([orgs, rules, ocr, lang, date.today().isoformat(), VERSION]).encode()
        ).hexdigest()
        key = f"scan:{self.pid}"
        cached = not force and fingerprint == self.get(key)
        old = {
            p: (stamp, s, o, r, st)
            for p, stamp, s, o, r, st in self.db.execute(
                "SELECT path,stamp,data,org,rule,status FROM document WHERE period=?", (self.pid,)
            )
        }
        classify = Classifier(orgs, rules, self.month)
        docs = []
        seen = set()
        processed = 0
        roots = self.sources() + [o["folder"] for o in orgs if o["folder"]]
        for path, stamp, error in walk(list(dict.fromkeys(roots))):
            path = str(path)
            if not progress(len(docs)):
                return None
            canonical = os.path.normcase(path)
            if canonical in seen:
                continue
            seen.add(canonical)
            prev = old.pop(path, None)
            same = prev and prev[0] == str(stamp) and not error
            if same and cached and prev[4] != "error":
                d = json.loads(prev[1])
                d.update(org=prev[2], rule=prev[3], status=prev[4])
                d["flags"] = [v for v in d.get("flags", []) if v not in ("duplicate", "possible")]
                d.pop("duplicate_of", None)
            else:
                processed += 1
                try:
                    ext = (
                        {"error": error, "sha": "", "text": ""}
                        if error
                        else extract(path, ocr=ocr, lang=lang)
                    )
                    d = classify.classify(path, ext)
                    d.pop("text", None)
                except (OSError, ValueError, RuntimeError, KeyError, UnicodeError):
                    d = dict(
                        org=None,
                        rule=None,
                        status="error",
                        error=error or "corrupt",
                        flags=["error"],
                        reasons=["unreadable"],
                        sha="",
                        score=0,
                    )
                d["detected"] = d.get("period", "")
                if (
                    prev
                    and prev[4] in ("manual", "rejected")
                    and d.get("sha")
                    and d["sha"] == json.loads(prev[1]).get("sha")
                ):
                    d.update(org=prev[2], rule=prev[3], status=prev[4], decision=prev[4])
            d.update(path=path, stamp=str(stamp), period=self.month)
            docs.append(d)
        if not progress(len(docs)):
            return None
        if not processed and cached and not old:
            return (len(docs), 0)
        duplicates(docs)
        if not progress(len(docs)):
            return None
        with self.db:
            self.db.execute("DELETE FROM document WHERE period=?", (self.pid,))
            self.db.executemany(
                "INSERT INTO document VALUES(?,?,?,?,?,?,?,?)",
                (
                    (
                        self.pid,
                        d["path"],
                        d["stamp"],
                        d.get("org"),
                        d.get("rule"),
                        d.get("sha"),
                        d["status"],
                        dump(
                            {
                                k: v
                                for k, v in d.items()
                                if k not in ("org", "rule", "status", "path", "stamp")
                            }
                        ),
                    )
                    for d in docs
                ),
            )
            # Cancellation can arrive while SQLite is replacing a large snapshot.
            if not progress(len(docs)):
                self.db.rollback()
                return None
            self.log("scan", f"{processed} / {len(docs)}")
            self.db.execute("INSERT OR REPLACE INTO setting VALUES(?,?)", (key, dump(fingerprint)))
        return len(docs), processed

    def snapshot(self, all_periods=False):
        cells, docs = [], []
        for pid, m in self.db.execute(
            "SELECT id,month FROM period WHERE workspace=? ORDER BY month", (self.wid,)
        ):
            if pid != self.pid and not all_periods:
                continue
            files = self.documents(pid)
            docs.extend(files)
            cells.extend(matrix(self.items("org"), self.items("rule"), files, m))
        return cells, docs

    def backup(self, path, password=""):
        if self.path.exists() and Path(path).exists() and self.path.samefile(path):
            raise ValueError("unsafe")
        with closing(sqlite3.connect(":memory:")) as copy:
            self.db.backup(copy)
            raw = copy.serialize()
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(dir=Path(path).parent, delete=False) as f:
            tmp = Path(f.name)
        try:
            with pyzipper.AESZipFile(tmp, "w", compression=pyzipper.ZIP_DEFLATED) as z:
                if password:
                    z.setpassword(password.encode())
                    z.setencryption(pyzipper.WZ_AES, nbits=256)
                z.writestr("doccheck.sqlite", raw)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

    def restore(self, path, password=""):
        with pyzipper.AESZipFile(path) as z, closing(sqlite3.connect(":memory:")) as tmp:
            if z.namelist().count("doccheck.sqlite") != 1:
                raise ValueError("corrupt")
            if z.getinfo("doccheck.sqlite").file_size > 1024**3:
                raise ValueError("size")
            raw = z.read("doccheck.sqlite", pwd=password.encode() or None)
            tmp.deserialize(raw)
            tmp.execute("PRAGMA trusted_schema=OFF")
            if tmp.execute("PRAGMA user_version").fetchone() != (1,):
                raise ValueError("version")
            query = "SELECT name,sql FROM sqlite_schema ORDER BY name"
            if tmp.execute(query).fetchall() != self.db.execute(query).fetchall():
                raise ValueError("schema")
            if (
                tmp.execute("PRAGMA integrity_check").fetchone() != ("ok",)
                or tmp.execute("PRAGMA foreign_key_check").fetchone()
            ):
                raise ValueError("corrupt")
            # SQLite checks JSON syntax but not the record shapes used by the UI and scans.
            for workspace, month in tmp.execute("SELECT workspace,month FROM period"):
                try:
                    start = date.fromisoformat(month + "-01")
                except (ValueError, TypeError):
                    raise ValueError("corrupt") from None
                if workspace is None or start.isoformat()[:7] != month:
                    raise ValueError("corrupt")
            if (
                tmp.execute(
                    """SELECT 1 FROM item WHERE workspace IS NULL OR json_type(data) != 'object'
                   OR json_type(data, '$.name') IS NOT 'text'
                   OR (kind = 'org' AND json_type(data, '$.folder') IS NOT 'text')
                   OR (kind = 'template' AND json_type(data, '$.rules') IS NOT 'array') LIMIT 1"""
                ).fetchone()
                or tmp.execute(
                    """SELECT 1 FROM document WHERE period IS NULL OR json_type(data) != 'object'
                   OR json_type(data, '$.flags') IS NOT 'array' LIMIT 1"""
                ).fetchone()
            ):
                raise ValueError("corrupt")
            settings = {
                key: json.loads(value) for key, value in tmp.execute("SELECT key,value FROM setting")
            }
            current = settings.get("current")
            if current is not None and (
                type(current) is not int
                or not tmp.execute("SELECT id FROM period WHERE id=?", (current,)).fetchone()
            ):
                raise ValueError("corrupt")
            if settings.get("lang", "ru") not in ("ru", "kk", "en") or settings.get(
                "ocr_lang", "eng"
            ) not in ("rus", "eng", "kaz", "rus+kaz+eng"):
                raise ValueError("corrupt")
            scale = settings.get("scale", 100)
            if type(scale) is not int or not 85 <= scale <= 140:
                raise ValueError("corrupt")
            tmp.execute("DELETE FROM setting WHERE key LIKE 'watch%'")
            tmp.commit()
            tmp.backup(self.db)
        self.pid = self.get("current")
        self.load_period()


def limits(rule, month):
    days = calendar.monthrange(int(month[:4]), int(month[-2:]))[1]
    m = int(month[-2:])
    n = {
        "daily": days,
        "weekly": (days + 6) // 7,
        "quarterly": int(m % 3 == 0),
        "yearly": int(m == 12),
        "custom": int(month in [x.strip() for x in rule.get("schedule", "").split(",")]),
        "once": int(not rule.get("deadline") or rule["deadline"][:7] == month),
    }.get(rule.get("frequency"), 1)
    return n * rule.get("minimum", 1), n * rule.get("maximum", 1)


def matrix(orgs, rules, docs, month):
    groups = defaultdict(list)
    for d in docs:
        groups[d.get("org"), d.get("rule")].append(d)
    result = []
    seen = set()
    schedule = [(rule, *limits(rule, month)) for rule in rules]
    for org in orgs:
        for rule, minimum, maximum in schedule:
            group = groups.get((org["id"], rule["id"]), ())
            used = []
            flags = set()
            for d in group:
                flags.update(d.get("flags", []))
                flags.add(d["status"])
                digest = d.get("sha") or d["path"]
                if d["status"] not in ACCEPT or digest in seen or "duplicate" in d["flags"]:
                    continue
                if "possible" in d["flags"] and d["status"] != "manual":
                    continue
                seen.add(digest)
                used.append(d)
            required = bool(minimum and rule.get("required", True))
            count = len(used)
            complete = bool(minimum and count >= minimum)
            due = rule.get("deadline", "")
            if not minimum or (not required and not group):
                status = "na"
            elif count > maximum:
                status = "review"
            elif complete:
                status = next(
                    (s for s in ("expiring", "manual") if any(d["status"] == s for d in used)), "received"
                )
            else:
                status = next(
                    (
                        s
                        for s in (
                            "error",
                            "expired",
                            "wrong_org",
                            "wrong_period",
                            "review",
                            "possible",
                            "duplicate",
                            "rejected",
                        )
                        if s in flags
                    ),
                    "pending" if due and due >= date.today().isoformat() else "missing",
                )
            result.append(
                dict(
                    org=org["id"],
                    organization=org["name"],
                    rule=rule["id"],
                    name=rule["name"],
                    period=month,
                    owner=rule.get("owner") or org.get("owner", ""),
                    required=required,
                    minimum=minimum,
                    count=count,
                    complete=complete,
                    deadline=due,
                    status=status,
                    flags=sorted(flags),
                )
            )
    return result


def totals(cells):
    mandatory = [c for c in cells if c["required"]]
    done = sum(c["complete"] for c in mandatory)
    return done, len(mandatory), round(100 * done / len(mandatory)) if mandatory else None


def presets(lang):
    return json.loads((ROOT / "templates" / f"{lang}.json").read_text(encoding="utf8"))
