"""Light helpers shared by the applier guard and apply_tools: the per-job key and the URL allow-list.

Imports only the standard library (no jobqueue, gspread or jobbot.config), so the PreToolUse hook starts fast and
cannot be broken by a config problem. apply_tools and rating_tools re-export these names.
"""
from __future__ import annotations

import hashlib
import ipaddress
import re
from urllib.parse import urlparse

KNOWN_ATS_DOMAINS = (
    "greenhouse.io", "lever.co", "ashbyhq.com", "myworkdayjobs.com", "myworkdaysite.com", "workday.com",
    "smartrecruiters.com", "workable.com", "icims.com", "taleo.net", "successfactors.com", "successfactors.eu",
    "jobvite.com", "bamboohr.com", "recruitee.com", "teamtailor.com", "personio.de", "personio.com", "breezy.hr",
    "jazzhr.com", "applytojob.com", "rippling.com", "dover.com", "wellfound.com", "ycombinator.com",
    "workatastartup.com",
)
MAIL_HOST = "mail.google.com"  # always denied in the browser
SECOND_LEVEL = {"co", "com", "org", "gov", "ac", "net", "edu"}


def safe_key(job_key: str) -> str:
    """Short filesystem-safe name: sanitized prefix (<= 40 chars) + "_" + 8 hex of sha1(job_key). Collision-free in
    practice ('workday:acme:R_1' and 'workday:acme:R1' differ). The one source of truth for per-job paths
    (rating_tools.safe_key is the same function; a test keeps them equal)."""
    raw = str(job_key or "job")
    prefix = re.sub(r"[^A-Za-z0-9\-_.]", "", raw)[:40].strip(".") or "job"
    return f"{prefix}_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:8]}"


# ── URL allow-list ───────────────────────────────────────────────────────────

def _norm_host(host: str) -> str:
    """Lowercased, trailing-dot-stripped, IDNA-encoded host; "" when it cannot be encoded."""
    host = (host or "").strip().lower().rstrip(".")
    if not host:
        return ""
    try:
        return host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return ""


def _host(url: str) -> str:
    try:
        return _norm_host(urlparse(url).hostname or "")
    except ValueError:
        return ""


def registrable(host: str) -> str:
    """Last two labels of a host; three for co.uk / com.au style suffixes."""
    labels = [x for x in host.split(".") if x]
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _under(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


HOST_RE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*")


def url_allowed(url: str, job_url: str, ats: str) -> tuple[bool, str]:
    """Strict: Chrome treats backslash as slash and ignores tabs/newlines, so anything odd is refused outright."""
    if not isinstance(url, str) or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 or ch == "\\" for ch in url):
        return False, "URL contains a backslash, whitespace or control character"
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        return False, "unparseable URL"
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        return False, f"scheme {scheme or 'none'!r} not allowed"
    if "@" in parsed.netloc:
        return False, "URL with userinfo is not allowed"
    if port not in (None, 80, 443):
        return False, f"port {port} is not allowed"
    raw_host = (parsed.hostname or "").rstrip(".")
    if not raw_host:
        return False, "URL has no host"
    host = _norm_host(raw_host)
    if not host:
        return False, "host is not IDNA-encodable"
    if "[" in parsed.netloc or not HOST_RE.fullmatch(host):
        return False, "host is not a plain DNS name"
    try:
        ipaddress.ip_address(host)
        return False, "IP-literal hosts are not allowed"
    except ValueError:
        pass
    if host.rsplit(".", 1)[-1].isdigit():
        return False, "numeric host is not allowed"
    if _under(host, "linkedin.com"):
        return False, "linkedin.com is never allowed"
    if _under(host, MAIL_HOST):
        return False, "mail is read by the supervisor via the Gmail connector, never in the browser"
    job_host = _host(job_url)
    if job_host and registrable(host) == registrable(job_host):
        return True, "same domain as the job posting"
    for dom in KNOWN_ATS_DOMAINS:
        if _under(host, dom):
            return True, f"known ATS domain {dom}"
    return False, f"{host} is not the job's domain or a known ATS domain"
