"""Reliability fixes: one time zone source of truth, lazy search config."""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from jobbot import config
from jobbot import jobqueue as q

ROOT = Path(__file__).resolve().parent.parent


def test_local_tz_defaults_to_search_local_tz(monkeypatch):
    q._targets_tz_name.cache_clear()
    monkeypatch.setattr(q, "_targets_tz_name", lambda: "")
    monkeypatch.setattr(config, "_SEARCH", {**config.search(), "local_tz": "Asia/Tokyo"})
    assert str(q.local_tz()) == "Asia/Tokyo"
    assert str(q.local_tz({})) == "Asia/Tokyo"
    assert str(q.local_tz({"timezone": "Europe/Paris"})) == "Europe/Paris"
    # date-only posted_at is always in the scraper's zone
    assert q.parse_ts("2026-12-10").tzinfo is not None
    assert str(q.parse_ts("2026-12-10").tzinfo) == "Asia/Tokyo"


def test_targets_timezone_overrides_everywhere(monkeypatch):
    monkeypatch.setattr(q, "_targets_tz_name", lambda: "Europe/Paris")
    at = datetime(2026, 12, 10, 23, 30, tzinfo=UTC)  # Dec 11 in Paris, Dec 10 in New York
    assert q.local_date(at).isoformat() == "2026-12-11"
    assert q.local_date(at, {"timezone": "America/New_York"}).isoformat() == "2026-12-10"


def test_import_never_reads_search_yaml(tmp_path):
    bad = tmp_path / "search.yaml"
    bad.write_text("keywords: [unclosed\n", encoding="utf-8")
    code = (
        "from jobbot import config, filters, jobqueue, sources\n"
        "try:\n    config.KEYWORDS\nexcept config.SearchConfigError:\n    print('lazy-ok')\n"
    )
    env = {**__import__("os").environ, "JOBBOT_SEARCH_FILE": str(bad)}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert "lazy-ok" in out.stdout, out.stderr


def test_unknown_config_attribute_still_raises():
    import pytest

    with pytest.raises(AttributeError):
        config.NOT_A_SETTING  # noqa: B018


def test_base_pdf_rerendered_when_resume_sources_newer(tmp_path):
    import os
    import time

    from scripts import rating_tools as rt

    base = tmp_path / "base"
    base.mkdir()
    pdf = base / "ml.pdf"
    pdf.write_bytes(b"%PDF")
    calls = []

    def renderer(v, d, w):
        calls.append(v)
        return pdf

    # fresh today, sources older: reused
    rt.ensure_base_pdfs({"ml"}, base, tmp_path, renderer, sources_mtime=pdf.stat().st_mtime - 10)
    assert calls == []
    # sources edited after the PDF was rendered (same day): re-render
    rt.ensure_base_pdfs({"ml"}, base, tmp_path, renderer, sources_mtime=time.time() + 5)
    assert calls == ["ml"]
    # old PDF from yesterday: re-render even with no sources
    old = time.time() - 2 * 86400
    os.utime(pdf, (old, old))
    rt.ensure_base_pdfs({"ml"}, base, tmp_path, renderer, sources_mtime=0.0)
    assert calls == ["ml", "ml"]


class _Ws:
    title = "Jobs"

    def __init__(self, rows):
        self.rows = rows
        self.writes = []

    def get_all_values(self):
        return [list(r) for r in self.rows]

    def col_values(self, n):
        return [r[n - 1] for r in self.rows]

    def batch_update(self, updates, value_input_option=None):
        self.writes.extend(updates)


def test_tab_flush_refuses_when_row_now_holds_another_key():
    import pytest

    ws = _Ws([["job_key", "status"], ["a", "ready"], ["b", "ready"]])
    tab = q.Tab(ws)
    tab.set(tab.rows[1], "status", "claimed")
    ws.rows.pop(1)  # a concurrent archive deleted row "a": "b" now sits on row 2
    with pytest.raises(q.SheetChangedError):
        tab.flush()
    assert ws.writes == []


def test_tab_flush_writes_when_keys_unchanged():
    ws = _Ws([["job_key", "status"], ["a", "ready"], ["b", "ready"]])
    tab = q.Tab(ws)
    tab.set(tab.rows[1], "status", "claimed")
    assert tab.flush() == 1
    assert len(ws.writes) == 1
