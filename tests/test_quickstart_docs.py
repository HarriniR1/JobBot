"""The scraper quickstart stays in step with the code: every search.yaml key, secret and workflow name it names exists,
and the entry points (README, AGENTS.md) link to it."""

from __future__ import annotations

import re

import yaml

from jobbot import config

ROOT = config.ROOT
QUICK = (ROOT / "docs" / "QUICKSTART_SCRAPER.md").read_text(encoding="utf-8")


def test_entry_points_link_the_quickstart():
    assert "docs/QUICKSTART_SCRAPER.md" in (ROOT / "README.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "docs/QUICKSTART_SCRAPER.md" in agents and "CLAUDE.md" in agents


def test_every_search_key_is_explained():
    keys = set(yaml.safe_load(config.SEARCH_FILE.read_text(encoding="utf-8")))
    table = set(re.findall(r"^\| `([a-z_]+)`", QUICK, re.M)) | set(re.findall(r"`(role_nouns_\w+)`", QUICK))
    assert keys <= table, keys - table


def test_secrets_and_workflows_exist():
    flows = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / ".github" / "workflows").glob("*.yml")}
    every = "".join(flows.values())
    for secret in ("GOOGLE_SERVICE_ACCOUNT", "JOBS_SHEET_ID", "EMAIL_USER", "EMAIL_PASS", "EMAIL_RECEIVER",
                   "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
        assert f"`{secret}`" in QUICK and f"secrets.{secret}" in every, secret
    names = {re.search(r"^name: (.+)$", t, re.M).group(1).strip() for t in flows.values()}
    for name in ("Job boards", "ATS poll", "Weekly"):
        assert name in names and f"**{name}**" in QUICK, name
    assert "0 11 * * *" in flows["boards.yml"] and "--mode digest" in flows["boards.yml"]
    assert (ROOT / "migrations" / "001_job_key.sql").is_file()
