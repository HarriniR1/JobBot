"""H-1B track record per employer, from data/h1b_sponsors.csv (built by scripts/h1b_data.py from the public USCIS
H-1B Employer Data Hub). Past filings are a signal, not a promise."""

from __future__ import annotations

import csv
import functools
import re
import unicodedata
from pathlib import Path

from jobbot import config

H1B_FILE = config.DATA_DIR / "h1b_sponsors.csv"
COLUMNS = ["employer_norm", "employer_name", "fiscal_year", "initial_approvals", "continuing_approvals"]

# Legal-form words only; trailing ones are removed. Words like "technologies" or "systems" stay (conservative).
_SUFFIXES = {"inc", "incorporated", "llc", "llp", "lp", "lllp", "pllc", "pc", "corp", "corporation", "ltd", "limited",
             "co", "company", "plc", "gmbh", "usa", "us", "na"}
# Normalized employer name -> the name job boards use. Only unambiguous ones.
_ALIASES = {"amazon com services": "amazon", "amazon services": "amazon", "meta platforms": "meta",
            "alphabet": "google"}


def norm_employer(name) -> str:
    """Lowercase, accents and punctuation dropped, `.com` removed, trailing legal suffixes (inc, llc, corp, ...)
    stripped. "Stripe, Inc." and "STRIPE INC" both give "stripe"."""
    t = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\.com\b", " com", t.replace("&", " and "))
    words = re.sub(r"[^a-z0-9]+", " ", t).split()
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    out = " ".join(words)
    return _ALIASES.get(out, out)


def employer_keys(name) -> list[str]:
    """Keys an employer name is filed under: the legal name, and the trade name after "DBA" when there is one."""
    parts = re.split(r"\s+(?:dba(?:\s+as)?|d/b/a|doing business as)\s+", str(name or ""), flags=re.I)
    keys = [norm_employer(p) for p in parts if p.strip()]
    return list(dict.fromkeys(k for k in keys if k))


@functools.cache
def load_records(path: Path = H1B_FILE) -> dict[str, dict[int, int]]:
    """{employer_norm: {fiscal_year: initial + continuing approvals}}; {} when the file is missing."""
    out: dict[str, dict[int, int]] = {}
    if not Path(path).exists():
        return out
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                year = int(r["fiscal_year"])
                n = int(r["initial_approvals"] or 0) + int(r["continuing_approvals"] or 0)
            except (KeyError, ValueError):
                continue
            out.setdefault(r["employer_norm"], {})[year] = out.get(r["employer_norm"], {}).get(year, 0) + n
    return out


def h1b_record(company, path: Path | None = None) -> int | None:
    """H-1B approvals (initial + continuing) in the employer's latest filed year, or None when not on file.
    Whole normalized-name match only, so "Apple" never matches "Applebee's"."""
    key = norm_employer(company)
    if not key:
        return None
    years = (load_records(path) if path else load_records()).get(key)
    if not years:
        return None
    return years[max(years)] or None
