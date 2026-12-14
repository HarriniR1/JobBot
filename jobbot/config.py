"""Settings shared by every stage. Secrets come only from the environment."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
COMPANIES_FILE = DATA_DIR / "companies.csv"
ATS_BOARDS_FILE = DATA_DIR / "ats_boards.csv"


def load_env() -> None:
    """Loads ROOT/.env for local runs (git-ignored). No-op on GitHub Actions."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(ROOT / ".env")


def utf8_stdio() -> None:
    """Makes stdout/stderr UTF-8 (undecodable output becomes `?`), so Sheet text never crashes a cp1252 console."""
    import sys

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)  # absent on a StringIO under test
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# Regions the scraper keeps (target_regions / countries in config/search.yaml, loaded below as TARGET_REGIONS and
# COUNTRIES): the location filter, jobspy Europe queries and the speedyapply INTL list follow them.


# ── jobspy (LinkedIn / Indeed / Google) ──────────────────────────────────────
# How far back jobspy searches. Wider than the schedule so a failed or late
# run doesn't lose postings; history dedup removes the overlap.
HOURS_OLD = 72
RESULTS_WANTED = 100               # Indeed (and Google if enabled), per query
# KEYWORDS is split into this many slots; each boards run covers one slot,
# and the three daily runs cover them all.
KEYWORD_SLOTS = 3
SLEEP_BETWEEN_QUERIES = (8, 20)    # seconds between Indeed/Google queries
# Google Jobs via jobspy returned nothing for every query on Dec 7; off until fixed.
JOBSPY_GOOGLE = False

# LinkedIn throttles hard (HTTP 429 on 21 of 22 queries from a home IP on Dec 7),
# so it is a small, capped extra: a few queries per run alternating US/Europe,
# rotated by day so every keyword gets both regions over time.
LINKEDIN_MAX_QUERIES = 8
LINKEDIN_RESULTS_WANTED = 25
LINKEDIN_SLEEP_BETWEEN_QUERIES = (30, 60)
LINKEDIN_STOP_AFTER_ERRORS = 2     # consecutive failed queries → skip the rest this run
# LinkedIn region for the Europe half of the queries ("" = US only).
JOBSPY_EUROPE_LOCATION = "Europe"
LINKEDIN_DETAIL_MAX = 20           # description fetches per run; stops at the first 429
LINKEDIN_DETAIL_SLEEP = (4, 8)     # seconds between LinkedIn description fetches

# KEYWORDS (search titles) come from config/search.yaml, loaded below.

# ── Company matching ─────────────────────────────────────────────────────────
# Unlisted companies are kept as match_type="unlisted". Indeed size labels
# at or above these upgrade them to match_type="size".
MIN_EMPLOYEES = 1000
MIN_REVENUE_USD = 1_000_000_000
LOG_TOP_UNLISTED_COMPANIES = 20

# ── Freshness / digest ───────────────────────────────────────────────────────
# Rows whose known posting date is older than this are dropped before the
# Sheet (the rating step skips anything older than max_age_days anyway).
# Rows with no posting date are kept.
MAX_POSTING_AGE_DAYS = 30
DIGEST_MAX_ROWS = 150              # the email shows the best rows; the rest are in the Sheet

# ── History dedup ────────────────────────────────────────────────────────────
# A posting with a new ID but the same (company, title, first location) as one
# seen within this many days is treated as the same job from another source.
MERGE_WINDOW_DAYS = 30

# ── Sheet ────────────────────────────────────────────────────────────────────
DESCRIPTION_MAX_CHARS = 45_000     # Sheets caps a cell at 50,000
SHEET_CHUNK_ROWS = 200
SHEET_CHUNK_BYTES = 4_000_000

# ── HTTP ─────────────────────────────────────────────────────────────────────
HTTP_TIMEOUT = 20
HTTP_MIN_INTERVAL = 1.0            # seconds between requests to the same host
# Hosts that 429 at the default pace (Workable did on 70 of 94 boards at 1 req/s with 2 in flight).
HOST_MIN_INTERVAL = {"apply.workable.com": 3.0}
# Posted dates are computed in this zone (the scraper runs in UTC on GitHub Actions).
# LOCAL_TZ comes from config/search.yaml.

USER_AGENT = "JobBot/2.0 (personal job search)"

# ── Workday ──────────────────────────────────────────────────────────────────
# Workday's search is per tenant; each term is paged up to the cap below.
# WORKDAY_SEARCH_TERMS comes from config/search.yaml.
WORKDAY_MAX_PAGES_PER_TERM = 3     # 20 postings per page

# ── Detail pages (new rows only) ─────────────────────────────────────────────
DETAIL_FETCH_MAX = 800             # ATS detail fetches per run; the rest keep list data


# ── Search settings (config/search.yaml) ─────────────────────────────────────
# The user-tunable, field-specific lists. Committed to the user's fork because the scraper runs in GitHub
# Actions, which cannot see the git-ignored candidate/ folder. Env JOBBOT_SEARCH_FILE points elsewhere (tests).
SEARCH_FILE = ROOT / "config" / "search.yaml"
_LIST_KEYS = (
    "keywords", "workday_search_terms", "big_tech", "services", "strict_tier_names", "corporate_suffixes",
    "domain_prefix", "domain_words", "role_nouns_prefix", "role_nouns_words", "exclude_title_terms",
)
_NONEMPTY = ("keywords", "workday_search_terms", "domain_prefix", "exclude_title_terms")


class SearchConfigError(ValueError):
    """config/search.yaml is missing, unreadable or malformed. The message says what to fix."""


def load_search(path: Path | None = None) -> dict:
    """Reads and validates the search file: {local_tz, <list keys>} with every list a list of non-empty strings."""
    path = path or Path(os.environ.get("JOBBOT_SEARCH_FILE") or SEARCH_FILE)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SearchConfigError(f"{path}: cannot read ({exc}). Restore it from git: it ships with the repo.") from exc
    try:
        import yaml

        data = yaml.safe_load(text)
    except Exception as exc:  # yaml.YAMLError and import problems alike
        raise SearchConfigError(f"{path}: not valid YAML ({exc})") from exc
    if not isinstance(data, dict):
        raise SearchConfigError(f"{path}: must be a mapping of settings (keywords: [...], ...)")
    out: dict = {}
    tz = data.get("local_tz")
    if not isinstance(tz, str) or not tz.strip():
        raise SearchConfigError(f"{path}: local_tz must be a time zone name such as America/New_York")
    try:
        from zoneinfo import ZoneInfo

        ZoneInfo(tz.strip())
    except Exception as exc:
        raise SearchConfigError(f"{path}: local_tz {tz!r} is not a known time zone") from exc
    out["local_tz"] = tz.strip()
    for key in _LIST_KEYS:
        value = data.get(key)
        if not isinstance(value, list):
            raise SearchConfigError(f"{path}: {key} must be a list (use [] for none)")
        bad = [v for v in value if not isinstance(v, str) or not v.strip()]
        if bad:
            raise SearchConfigError(f"{path}: {key} must contain only non-empty text, found {bad[0]!r}")
        if key in _NONEMPTY and not value:
            raise SearchConfigError(f"{path}: {key} must not be empty")
        out[key] = [v.strip() for v in value]
    out.update(_load_regions(data, path))
    out.update(_load_scope(data, path))
    return out


def _load_scope(data: dict, path: Path) -> dict:
    """Optional max_years_experience (0-30, default 2) and drop_institutions (default true: drop unlisted
    universities, hospitals, schools and government employers; set false for nursing, teaching, public service)."""
    years = data.get("max_years_experience", 2)
    if isinstance(years, bool) or not isinstance(years, int) or not 0 <= years <= 30:
        raise SearchConfigError(f"{path}: max_years_experience must be a whole number from 0 to 30")
    drop = data.get("drop_institutions", True)
    if not isinstance(drop, bool):
        raise SearchConfigError(f"{path}: drop_institutions must be true or false")
    return {"max_years_experience": years, "drop_institutions": drop}


BUILTIN_REGIONS = ("us", "europe")


def _load_regions(data: dict, path: Path) -> dict:
    """Optional target_regions (us / europe, default [us]) and countries (extra country or city names to keep)."""
    out: dict = {}
    for key, default in (("target_regions", ["us"]), ("countries", [])):
        value = data.get(key, default)
        if value is None:
            value = []
        if not isinstance(value, list):
            raise SearchConfigError(f"{path}: {key} must be a list (use [] for none)")
        bad = [v for v in value if not isinstance(v, str) or not v.strip()]
        if bad:
            raise SearchConfigError(f"{path}: {key} must contain only non-empty text, found {bad[0]!r}")
        out[key] = list(dict.fromkeys(v.strip().lower() for v in value))
    unknown = [r for r in out["target_regions"] if r not in BUILTIN_REGIONS]
    if unknown:
        raise SearchConfigError(
            f"{path}: target_regions {unknown} not recognized "
            "(use us and/or europe; for other countries list them under countries)")
    if not out["target_regions"] and not out["countries"]:
        raise SearchConfigError(f"{path}: set target_regions (us, europe) or countries so some location is kept")
    return out


_SEARCH: dict | None = None
# Module attribute -> search.yaml key. Resolved on first use (PEP 562), so a typo in config/search.yaml breaks only
# what reads those names (the scraper, filters, company tiers), not every script that imports `config`.
_SEARCH_ATTRS = {
    "LOCAL_TZ": "local_tz",
    "TARGET_REGIONS": "target_regions",
    "COUNTRIES": "countries",
    "KEYWORDS": "keywords",
    "WORKDAY_SEARCH_TERMS": "workday_search_terms",
    "BIG_TECH": "big_tech",
    "SERVICES": "services",
    "STRICT_TIER_NAMES": "strict_tier_names",
    "CORPORATE_SUFFIXES": "corporate_suffixes",
    "DOMAIN_PREFIX": "domain_prefix",
    "DOMAIN_WORDS": "domain_words",
    "ROLE_NOUNS_PREFIX": "role_nouns_prefix",
    "ROLE_NOUNS_WORDS": "role_nouns_words",
    "EXCLUDE_TITLE_TERMS": "exclude_title_terms",
}


def search() -> dict:
    """The validated search settings, loaded once (raises SearchConfigError)."""
    global _SEARCH
    if _SEARCH is None:
        _SEARCH = load_search()
    return _SEARCH


def __getattr__(name: str):
    key = _SEARCH_ATTRS.get(name)
    if key is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = search()[key]
    return tuple(value) if name in ("TARGET_REGIONS", "COUNTRIES") else value


# Company tiers (priority ranking). Matched as whole words on the normalized company name (jobqueue.builtin_tier).
# BIG_TECH scores 1.0, SERVICES 0.3. STRICT_TIER_NAMES are common English words (or names other firms share): the
# company must be exactly the word, optionally followed only by corporate-suffix words, so "Block Financial" or
# "Apple Hospitality" do not match.
# BIG_TECH, SERVICES, STRICT_TIER_NAMES, CORPORATE_SUFFIXES and the title-filter lists load lazily (see above).
