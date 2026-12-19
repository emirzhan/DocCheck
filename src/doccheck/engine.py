# Copyright 2026 emirzhan
# SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
"""Explainable, offline matching. Never persist raw text or untrusted filenames as reasons."""

import hashlib
import re
import unicodedata
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import regex
from rapidfuzz import fuzz, process

from .readers import extract, render_pdf, safe_bytes, walk

__all__ = ["Classifier", "duplicates", "extract", "render_pdf", "safe_bytes", "walk"]

_MONTHS = (
    "январь января янв january jan қаңтар",
    "февраль февраля фев february feb ақпан",
    "март марта мар march mar наурыз",
    "апрель апреля апр april apr сәуір",
    "май мая may мамыр",
    "июнь июня июн june jun маусым",
    "июль июля июл july jul шілде",
    "август августа авг august aug тамыз",
    "сентябрь сентября сент сен september sept sep қыркүйек",
    "октябрь октября окт october oct қазан",
    "ноябрь ноября ноя november nov қараша",
    "декабрь декабря дек december dec желтоқсан",
)
_MONTH = {alias: m for m, aliases in enumerate(_MONTHS, 1) for alias in aliases.split()}
_MONTH_WORD = "|".join(sorted(_MONTH, key=len, reverse=True))
_NAMED = re.compile(
    rf"(?<!\w)(?:(\d{{1,2}})\s+({_MONTH_WORD})|({_MONTH_WORD})\s+(\d{{1,2}}),?)\s+(20\d{{2}})(?!\d)", re.I
)
_NUMERIC = re.compile(
    r"(?<!\d)(?:(20\d{2})[./_-](\d{1,2})(?:[./_-](\d{1,2}))?"
    r"|(?:(\d{1,2})[./_-])?(\d{1,2})[./_-](20\d{2}))(?!\d)"
)
_YEAR = re.compile(r"(?<!\d)20\d{2}(?!\d)")
_EXPIRY = re.compile(
    r"(?:действител\w*\s+до|срок\s+действия(?:\s+до)?|год\w*\s+до|действует\s+до|"
    r"истекает|expir(?:ation|y|es)(?:\s+date)?|valid\s+(?:until|through|to)|жарамдылық\s+мерзімі)"
    r"\s*[:=-]?\s*((?:\d{1,4}[./_-]){2}\d{1,4}|"
    rf"\d{{1,2}}\s+(?:{_MONTH_WORD})\s+20\d{{2}}|(?:{_MONTH_WORD})\s+\d{{1,2}},?\s+20\d{{2}})(?!\d)",
    re.IGNORECASE,
)
_IDENTIFIER = re.compile(r"(?<!\d)\d{12}(?!\d)")
_EXPLICIT_ID = re.compile(r"(?<![^\W_])(?:бин|иин|бсн|жсн|iin|bin)[ \t:№#_-]*(\d{12})(?!\d)", re.I)
_NUMBER = re.compile(r"(?:№|#|\bno\.?|\bномер)\s*([a-zа-я0-9-]{2,40})\b", re.I)
_NONWORD = re.compile(r"[\W_]+")
_LEGAL = re.compile(r"^(?:ооо|ип|тоо|ао|оао|жшс|жк|llp|llc|ltd|ипк) ")
_LIST = re.compile(r"[,;\n|]+")


def _normal(s):
    return _NONWORD.sub(" ", unicodedata.normalize("NFKC", s).casefold().replace("ё", "е")).strip()


def _parts(s):
    return [v.strip() for v in _LIST.split(s or "") if v.strip()]


def _hash(s):
    return hashlib.sha256(s.encode()).hexdigest()


def _ymd(match):
    year, month, day, d, m, y = match.groups()
    return date(int(year or y), int(month or m), int(day or d or 1)), bool(day or d)


def _named_date(match):
    day, month, m, d, year = match.groups()
    return date(int(year), _MONTH[(month or m).casefold()], int(day or d))


def _dates(source):
    expiry, exact, months, years = set(), set(), set(), set()
    invalid = False
    for match in _EXPIRY.finditer(source):
        value = _NUMERIC.fullmatch(match[1])
        try:
            if value:
                expiry.add(_ymd(value)[0])
            elif named := _NAMED.fullmatch(match[1]):
                expiry.add(_named_date(named))
            else:
                raise ValueError
        except ValueError:
            invalid = True
    source = _EXPIRY.sub(" ", source)
    for match in _NAMED.finditer(source):
        try:
            exact.add(_named_date(match))
        except ValueError:
            invalid = True
    for match in _NUMERIC.finditer(source):
        try:
            found, full = _ymd(match)
            if full:
                exact.add(found)
            months.add(found.month)
            years.add(found.year)
        except ValueError:
            invalid = True
    years.update(map(int, _YEAR.findall(source)))
    months.update(_MONTH[m] for m in set(_normal(source).split()) if m in _MONTH)
    return months, years, exact, expiry, invalid


class _Index:
    """Index by first token so matching cost does not grow linearly with every customer."""

    def __init__(self):
        self.entries = defaultdict(list)

    def add(self, label, owner):
        key = _normal(label)
        if len(key) >= 2:
            self.entries[key.split(" ", 1)[0]].append((" " + key + " ", owner))

    def find(self, normalized, tokens):
        found = set()
        sentence = " " + normalized + " "
        for key in self.entries.keys() & tokens:
            for phrase, owner in self.entries[key]:
                if phrase in sentence:
                    found.add(owner)
        return found


def _search(expression, source):
    if len(expression) > 512:
        raise ValueError("bad_rule")
    return regex.search(expression, source, regex.IGNORECASE, timeout=0.04) is not None


class Classifier:
    def __init__(self, orgs, rules, period):
        self.period = period
        self.year, self.month = map(int, period.split("-"))
        self.rules = {rule["id"]: rule for rule in rules}
        self.orgs, self.types, self.keys, self.ids = (_Index() for _ in range(4))
        self.folders = defaultdict(set)
        self.fuzzy = {}
        self.patterns = []
        self.bin_ids = defaultdict(set)
        for org in orgs:
            oid = org["id"]
            for label in [org.get("name"), org.get("short")]:
                if label:
                    self.orgs.add(label, oid)
                    short = _LEGAL.sub("", _normal(label))
                    if len(short) >= 3:
                        self.orgs.add(short, oid)
            for key in ["bin", "reg"]:
                value = str(org.get(key) or "").strip()
                if len(value) >= 4:
                    self.ids.add(value, oid)
                    if _IDENTIFIER.fullmatch(value):
                        self.bin_ids[value].add(oid)
            if org.get("folder"):
                self.folders[Path(org["folder"]).absolute()].add(oid)
        for rid, rule in self.rules.items():
            for name in [rule["name"], *_parts(rule.get("aliases"))]:
                self.types.add(name, rid)
                if len(_normal(name)) >= 5:
                    self.fuzzy[_normal(name)] = rid
            for key in _parts(rule.get("keywords")):
                self.keys.add(key, rid)
            if rule.get("pattern"):
                self.patterns.append((rid, rule["pattern"]))

    def classify(self, path, extracted):
        text = extracted.get("text") or ""
        error = extracted.get("error") or ""
        file = Path(path)
        name = file.stem
        # Limit folder evidence to the local filing context, not the whole user profile.
        folder = " ".join(file.parent.parts[-3:]).replace(".zip!", " ")
        source = f"{name}\n{folder}\n{text}"
        normalized = tuple(map(_normal, (name, folder, text)))
        tokens = tuple(set(s.split()) for s in normalized)
        reasons, flags = [], []
        problems = set()
        score = 0
        type_matches = set()
        for norm, words, reason, weight in zip(
            normalized, tokens, ["by_file", "by_folder", "by_text"], [30, 12, 35]
        ):
            matches = self.types.find(norm, words)
            if matches:
                reasons.append(reason)
                type_matches.update(matches)
                score += weight
        keywords = self.keys.find(normalized[2], tokens[2])
        if keywords:
            reasons.append("by_keyword")
            type_matches.update(keywords)
            score += 24
        for rid, pattern in self.patterns:
            try:
                if _search(pattern, f"{name}\n{text}"):
                    if "by_pattern" not in reasons:
                        reasons.append("by_pattern")
                        score += 30
                    type_matches.add(rid)
            except (regex.error, ValueError, TimeoutError, OverflowError, RecursionError):
                error = error or "bad_rule"
        if not type_matches and self.fuzzy:
            guess = process.extractOne(
                normalized[0], self.fuzzy.keys(), scorer=fuzz.WRatio, score_cutoff=78
            )
            if guess:
                type_matches.add(self.fuzzy[guess[0]])
                problems.add("by_fuzzy")
                score += 12
        if len(type_matches) > 1:
            problems.add("conflict")
        elif not type_matches:
            problems.add("no_type")
        elif score < 24:
            problems.add("by_folder")
        rule_id = next(iter(type_matches)) if len(type_matches) == 1 else None
        rule = self.rules.get(rule_id, {})

        org_ids, identifiers = set(), set()
        for norm, words in zip(normalized, tokens):
            org_ids.update(self.orgs.find(norm, words))
            identifiers.update(self.ids.find(norm, words))
        if org_ids:
            reasons.append("by_name")
            score += 21
        if identifiers:
            reasons.append("by_id")
            score += 30
        bound = set()
        if self.folders:
            for parent in Path(str(file).partition("!/")[0]).absolute().parents:
                bound.update(self.folders.get(parent, ()))
        if bound and "by_folder" not in reasons:
            reasons.append("by_folder")
            score += 15
        org_ids.update(identifiers)
        org_ids.update(bound)
        if len(org_ids) > 1 or any(num not in self.bin_ids for num in _EXPLICIT_ID.findall(source)):
            problems.add("conflict")
            flags.append("wrong_org")
        if not org_ids:
            problems.add("no_org")
        org_id = next(iter(org_ids)) if len(org_ids) == 1 else None

        months, years, dates, expiry, invalid = _dates(source)
        frequency = rule.get("frequency", "monthly")
        period = ""
        if months or years:
            reasons.append("by_date")
        if len(months) == 1 and len(years) == 1:
            period = f"{min(years):04d}-{min(months):02d}"
        if len(months) > 1 or len(years) > 1 or len(expiry) > 1:
            problems.add("conflict")
        if invalid:
            problems.add("bad_date")
        if frequency != "once":
            if not years or (not months and frequency != "yearly"):
                problems.add("no_period")
            elif len(years) == 1 and len(months) <= 1:
                mismatch = self.year not in years
                if frequency == "quarterly":
                    mismatch |= (min(months) - 1) // 3 != (self.month - 1) // 3
                elif frequency != "yearly":
                    mismatch |= self.month not in months
                if mismatch:
                    flags.append("wrong_period")
                else:
                    score += 25
        else:
            score += 20

        expires = min(expiry) if expiry else None
        if not expires and rule.get("validity"):
            if len(dates) == 1:
                try:
                    expires = min(dates) + timedelta(days=int(rule["validity"]))
                except (OverflowError, TypeError, ValueError):
                    error = error or "bad_rule"
            else:
                problems.add("bad_date")
        if expires:
            days = (expires - date.today()).days
            if days < 0:
                flags.append("expired")
            elif days <= 30:
                flags.append("expiring")
        extensions = {v.lower().lstrip("*.") for v in re.split(r"[,;|\s]+", rule.get("formats") or "") if v}
        if extensions and "" not in extensions and file.suffix.lower()[1:] not in extensions:
            problems.add("bad_format")
        if rule.get("check"):
            try:
                if not _search(rule["check"], text):
                    problems.add("failed_check")
            except (regex.error, ValueError, TimeoutError, OverflowError, RecursionError):
                error = error or "bad_rule"
        if extracted.get("ocr"):
            reasons.append("by_ocr")
            if extracted.get("weak"):
                problems.add("unreadable")
        if extracted.get("truncated"):
            problems.add("truncated")
        if not normalized[2]:
            problems.add("no_text")

        if error:
            status = "error"
            problems.add("unreadable")
        elif "conflict" in problems:
            status = "review"
        elif "wrong_period" in flags:
            status = "wrong_period"
        elif "expired" in flags:
            status = "expired"
        elif not type_matches:
            status = "unknown"
        elif problems:
            status = "review"
        elif "expiring" in flags:
            status = "expiring"
        else:
            status = "received"
        if status not in ("received", *flags):
            flags.append(status)
        reasons.extend(sorted(problems - set(reasons)))
        number = _NUMBER.search(text)
        ref_hash = ""
        if number and org_id and rule_id and period:
            ref_hash = _hash(f"{org_id}|{rule_id}|{period}|{number[1].casefold()}")
        return {
            "org": org_id,
            "rule": rule_id,
            "period": period,
            "score": min(55 if problems else 100, score),
            "status": status,
            "reasons": reasons,
            "flags": flags,
            "expires": expires.isoformat() if expires else "",
            "sha": extracted.get("sha") or "",
            "error": error,
            "text_hash": _hash(normalized[2])
            if len(normalized[2]) >= 16 and not extracted.get("truncated")
            else "",
            "ref_hash": ref_hash,
            "image_hash": extracted.get("image_hash", ""),
        }


def duplicates(docs):
    """Choose a canonical path, preserving the independently assigned period and review flags."""
    exact, text, refs, images = {}, {}, {}, {}
    priority = {"manual": 0, "received": 1, "expiring": 2, "rejected": 4, "error": 5}
    for doc in sorted(docs, key=lambda d: (priority.get(d["status"], 3), d["path"])):
        flags = doc["flags"] = [f for f in doc.get("flags", []) if f not in ("duplicate", "possible")]
        doc["duplicate_of"] = ""
        path = doc["path"]
        original = None
        for field, index in (("sha", exact), ("text_hash", text), ("ref_hash", refs)):
            key = doc.get(field)
            if not key:
                continue
            other = index.setdefault(key, path)
            if other != path and not original:
                original = other
                flags.append("duplicate" if field == "sha" else "possible")
        if doc.get("image_hash"):
            bits = int(doc["image_hash"], 16)
            for shift in (0, 16, 32, 48):
                prior, other = images.setdefault((shift, bits >> shift & 0xFFFF), (bits, path))
                if other != path and not original and (bits ^ prior).bit_count() <= 3:
                    original = other
                    flags.append("possible")
        doc["duplicate_of"] = original or ""
