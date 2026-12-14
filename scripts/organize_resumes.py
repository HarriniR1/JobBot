"""One-time move of per-job resume folders to the readable names (resumes/<Company>_<Title>_<hash>/).

New resumes already get these names (`render_resume.resume_dir`). This renames the older folders (named after the job
key, e.g. resumes/ashby18bc3ab7-..._49dfd91a/) and rewrites resume_file / cover_letter_file in the Jobs and Archive
tabs to match. Folders that no Sheet row points to are left alone and counted. Refuses to run while a rating or
contacts run holds the lock.

    python -m scripts.organize_resumes --dry-run   # show what would move
    python -m scripts.organize_resumes             # move folders, then update the Sheet (moves are undone if the
                                                   # Sheet write fails)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
TABS = ("Jobs", "Archive")
COLS = ("resume_file", "cover_letter_file")
SKIP_DIRS = {"base"}


def plan_moves(rows: list[dict], root: Path) -> dict:
    """rows: dicts with job_key, company, title, resume_file, cover_letter_file (and anything else).
    Returns {"moves": [(old_dir, new_dir)], "cells": [(row, col, new_value)], "skipped": [...]}."""
    from scripts.render_resume import resume_dir

    resumes = root / "resumes"
    moves: dict[str, str] = {}
    cells, skipped = [], []
    for r in rows:
        rf = str(r.get("resume_file") or "").strip().replace("\\", "/")
        parts = PurePosixPath(rf).parts
        if len(parts) != 3 or parts[0] != "resumes" or parts[1] in SKIP_DIRS:
            continue
        old = parts[1]
        new = resume_dir(str(r.get("job_key") or ""), str(r.get("company") or ""), str(r.get("title") or ""))
        if old == new:
            continue
        if moves.get(old, new) != new:
            skipped.append({"job_key": r.get("job_key"), "why": f"folder {old} is shared by two jobs"})
            continue
        if not (resumes / old).is_dir() and not (resumes / new).is_dir():
            skipped.append({"job_key": r.get("job_key"), "why": f"{rf} is missing"})
            continue
        if (resumes / old).is_dir() and (resumes / new).exists():
            skipped.append({"job_key": r.get("job_key"), "why": f"resumes/{new} already exists"})
            continue
        if (resumes / old).is_dir():
            moves[old] = new
        for col in COLS:
            v = str(r.get(col) or "").strip().replace("\\", "/")
            if v.startswith(f"resumes/{old}/"):
                cells.append((r, col, f"resumes/{new}/" + v[len(f"resumes/{old}/"):]))
    return {"moves": [(resumes / o, resumes / n) for o, n in moves.items()], "cells": cells, "skipped": skipped}


def orphans(root: Path, rows: list[dict]) -> list[str]:
    used = {PurePosixPath(str(r.get(c) or "").replace("\\", "/")).parts[1:2] for r in rows for c in COLS}
    used = {p[0] for p in used if p}
    if not (root / "resumes").is_dir():
        return []
    return sorted(d.name for d in (root / "resumes").iterdir()
                  if d.is_dir() and d.name not in used and d.name not in SKIP_DIRS)


def apply(plan: dict, tabs: list, dry_run: bool) -> int:
    """Moves the folders, then writes the cells; if the Sheet write fails, moves them back."""
    if dry_run:
        return len(plan["moves"])
    done = []
    try:
        for old, new in plan["moves"]:
            old.rename(new)
            done.append((old, new))
        by_tab: dict[int, object] = {}
        for row, col, value in plan["cells"]:
            tab = row["_tab"]
            tab.set(row, col, value)
            by_tab[id(tab)] = tab
        for tab in by_tab.values():
            tab.flush()
    except Exception:
        for old, new in reversed(done):
            if new.exists() and not old.exists():
                new.rename(old)
        raise
    return len(done)


def main(argv: list[str] | None = None) -> int:
    from jobbot import config
    from jobbot import jobqueue as q
    from scripts import runlock

    config.utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="show what would move; change nothing")
    args = ap.parse_args(argv)
    if runlock.lock_is_live():
        print("a rating or contacts run is active; try again when it finishes", file=sys.stderr)
        return 1
    config.load_env()
    from jobbot.sinks.sheet import open_sheet

    sh = open_sheet()
    rows, tabs = [], []
    for name in TABS:
        tab = q.open_tab(sh, name)
        if tab is None or "resume_file" not in tab.index:
            continue
        tabs.append(tab)
        for r in tab.rows:
            r["_tab"] = tab
            rows.append(r)
    plan = plan_moves(rows, ROOT)
    moved = apply(plan, tabs, args.dry_run)
    left = orphans(ROOT, rows)  # rows hold the new paths after a real run (Tab.set updates them)
    for old, new in plan["moves"][:10]:
        print(f"{old.name}  ->  {new.name}")
    if len(plan["moves"]) > 10:
        print(f"... and {len(plan['moves']) - 10} more")
    print(json.dumps({"dry_run": args.dry_run, "folders_moved": moved, "cells_updated": len(plan["cells"]),
                      "skipped": plan["skipped"][:20], "folders_no_row_points_to": len(left)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
