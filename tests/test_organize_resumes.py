"""Readable resume folders: resume_dir naming, render's title lookup, and the one-time move of old folders."""

from __future__ import annotations

import json

import pytest

from scripts import organize_resumes as org
from scripts import rating_tools as rt
from scripts import render_resume as rr


def test_resume_dir_is_readable_and_unique():
    key = "ashby:18bc3ab7-af6c-4cb5-9b6d-fffb120ecd69"
    name = rr.resume_dir(key, "Tacit Labs", "Research Engineer - Scientific Environments")
    assert name == f"Tacit-Labs_Research-Engineer-Scientific-Environments_{rt.safe_key(key)[-8:]}"
    assert rr.resume_dir("a", "Acme", "ML Engineer") != rr.resume_dir("b", "Acme", "ML Engineer")
    long = rr.resume_dir("k", "A" * 80, "Senior " * 30)
    assert len(long) <= 30 + 1 + 50 + 1 + 8 and long.endswith(rt.safe_key("k")[-8:])
    assert rr.resume_dir("k", "", "") == f"Company_{rt.safe_key('k')[-8:]}"
    assert rr.resume_dir("k", "Société Générale", "Data/ML (NYC)").startswith("Societe-Generale_Data-ML-NYC_")


def test_render_takes_the_title_from_the_tailor_queue(tmp_path):
    q = tmp_path / "to_tailor.jsonl"
    q.write_text(json.dumps({"job_key": "x", "company": "Acme", "title": "Data Scientist"}) + "\n", encoding="utf-8")
    plan = {"job_key": "x", "company": "Acme"}
    rr._fill_from_queue(plan, q)
    assert plan["title"] == "Data Scientist"
    other = {"job_key": "y", "company": "Acme"}
    rr._fill_from_queue(other, q)
    assert "title" not in other


class FakeTab:
    def __init__(self, rows):
        self.rows, self.index, self.flushed, self.fail = rows, {"resume_file": 0, "cover_letter_file": 1}, 0, False

    def set(self, row, col, value):
        row[col] = value

    def flush(self, dry_run=False):
        if self.fail:
            raise RuntimeError("sheet down")
        self.flushed += 1


def _setup(tmp_path):
    old = rt.safe_key("ashby:1")
    (tmp_path / "resumes" / old).mkdir(parents=True)
    (tmp_path / "resumes" / old / "Me_Resume_Acme.pdf").write_bytes(b"%PDF")
    (tmp_path / "resumes" / "base").mkdir()
    (tmp_path / "resumes" / "orphan_12345678").mkdir()
    tab = FakeTab([])
    rows = [
        {"job_key": "ashby:1", "company": "Acme", "title": "ML Engineer",
         "resume_file": f"resumes/{old}/Me_Resume_Acme.pdf", "cover_letter_file": "work/covers/x.txt", "_tab": tab},
        {"job_key": "base:1", "company": "B", "title": "T", "resume_file": "resumes/base/ml.pdf",
         "cover_letter_file": "", "_tab": tab},
        {"job_key": "gone:1", "company": "C", "title": "T", "resume_file": "resumes/nothere_1/x.pdf",
         "cover_letter_file": "", "_tab": tab},
    ]
    tab.rows = rows
    return old, tab, rows


def test_plan_and_apply_move_folders_and_rewrite_cells(tmp_path):
    old, tab, rows = _setup(tmp_path)
    plan = org.plan_moves(rows, tmp_path)
    new = rr.resume_dir("ashby:1", "Acme", "ML Engineer")
    assert [(o.name, n.name) for o, n in plan["moves"]] == [(old, new)]
    assert [(c, v) for _, c, v in plan["cells"]] == [("resume_file", f"resumes/{new}/Me_Resume_Acme.pdf")]
    assert [s["job_key"] for s in plan["skipped"]] == ["gone:1"]
    assert org.apply(plan, [tab], dry_run=True) == 1 and (tmp_path / "resumes" / old).is_dir()
    assert org.apply(plan, [tab], dry_run=False) == 1
    assert (tmp_path / "resumes" / new / "Me_Resume_Acme.pdf").is_file() and tab.flushed == 1
    assert rows[0]["resume_file"] == f"resumes/{new}/Me_Resume_Acme.pdf"
    assert org.orphans(tmp_path, rows) == ["orphan_12345678"]
    again = org.plan_moves(rows, tmp_path)
    assert again["moves"] == [] and again["cells"] == []


def test_failed_sheet_write_moves_folders_back(tmp_path):
    old, tab, rows = _setup(tmp_path)
    tab.fail = True
    with pytest.raises(RuntimeError):
        org.apply(org.plan_moves(rows, tmp_path), [tab], dry_run=False)
    assert (tmp_path / "resumes" / old / "Me_Resume_Acme.pdf").is_file()
