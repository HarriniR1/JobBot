"""Build data/h1b_sponsors.csv from the public USCIS H-1B Employer Data Hub files.

    python -m scripts.h1b_data [--years 2] [--dry-run]

Finds the yearly CSV links on the Data Hub files page, downloads the latest N fiscal years, sums approvals per
normalized employer (jobbot.visa.norm_employer) and writes a small aggregate. Free government data; no personal data
is sent. Past filings are a signal that a company has sponsored, not a promise that it will.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from pathlib import Path

import requests

from jobbot import visa

PAGE_URL = "https://www.uscis.gov/tools/reports-and-studies/h-1b-employer-data-hub/h-1b-employer-data-hub-files"
UA = "Mozilla/5.0 (compatible; JobBot data refresh)"
LINK_RE = re.compile(r'href="([^"]*h1b_datahubexport-(\d{4})\.csv)"', re.I)
MAX_ROWS = 40000   # keep the committed file small: all years, else the latest year only, else initial approvals only


def find_links(page_html: str, base: str = "https://www.uscis.gov") -> dict[int, str]:
    out = {}
    for href, year in LINK_RE.findall(page_html):
        out[int(year)] = href if href.startswith("http") else base + href
    return out


def aggregate(csv_text: str) -> dict[tuple[str, int], dict]:
    """{(employer_norm, fiscal_year): {name, initial, continuing}} from one Data Hub CSV."""
    out: dict[tuple[str, int], dict] = {}
    for r in csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff"))):
        name = (r.get("Employer") or "").strip()
        try:
            year = int(r.get("Fiscal Year") or 0)
            ini = int(r.get("Initial Approval") or 0)
            con = int(r.get("Continuing Approval") or 0)
        except ValueError:
            continue
        if not name or not year:
            continue
        for key in visa.employer_keys(name):
            e = out.setdefault((key, year), {"name": name, "initial": 0, "continuing": 0, "top": 0})
            e["initial"] += ini
            e["continuing"] += con
            if ini + con > e["top"]:  # display the spelling of the biggest filing row
                e["top"], e["name"] = ini + con, name
    return out


def build_rows(parts: list[dict]) -> list[dict]:
    merged: dict[tuple[str, int], dict] = {}
    for agg in parts:
        merged.update(agg)
    rows = [{"employer_norm": k, "employer_name": v["name"],
             "fiscal_year": y, "initial_approvals": v["initial"], "continuing_approvals": v["continuing"]}
            for (k, y), v in merged.items() if v["initial"] + v["continuing"] > 0]
    if len(rows) > MAX_ROWS:
        latest = max(r["fiscal_year"] for r in rows)
        rows = [r for r in rows if r["fiscal_year"] == latest]
    if len(rows) > MAX_ROWS:
        rows = [r for r in rows if r["initial_approvals"] >= 1]
    rows.sort(key=lambda r: (r["employer_norm"], -r["fiscal_year"]))
    return rows


def write_rows(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=visa.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def fetch(url: str) -> str:
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=120)
    resp.raise_for_status()
    return resp.content.decode("utf-8-sig", errors="replace")


def run(years: int, out: Path, dry_run: bool, fetch_fn=fetch) -> dict:
    links = find_links(fetch_fn(PAGE_URL))
    if not links:
        raise SystemExit(f"ERROR: no h1b_datahubexport-YYYY.csv links found on {PAGE_URL}")
    chosen = sorted(links, reverse=True)[:years]
    parts = []
    for y in chosen:
        print(f"downloading FY{y}: {links[y]}", flush=True)
        parts.append(aggregate(fetch_fn(links[y])))
    rows = build_rows(parts)
    if not rows:
        raise SystemExit("ERROR: no approvals found; refusing to overwrite the data file")
    if not dry_run:
        write_rows(rows, out)
    return {"years": chosen, "rows": len(rows), "written": not dry_run, "file": str(out)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--years", type=int, default=2, help="latest fiscal years to include (default 2)")
    ap.add_argument("--out", type=Path, default=visa.H1B_FILE)
    ap.add_argument("--dry-run", action="store_true", help="download and aggregate, write nothing")
    a = ap.parse_args(argv)
    try:
        print(run(a.years, a.out, a.dry_run))
    except requests.RequestException as exc:
        print(f"ERROR: download failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
