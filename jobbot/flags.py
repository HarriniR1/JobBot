"""Regex tagging of job-description requirements (clearance, citizenship, sponsorship, PhD)."""

from __future__ import annotations

import re

_I = re.IGNORECASE

_CLEARANCE_TERM = r"(?:clearance|ts\s*[/-]\s*sci|top\s+secret)"

_ACTIVE_RES = [
    re.compile(rf"\b(?:active|current|currently\s+(?:hold|possess|have))\b[^.\n]{{0,40}}?{_CLEARANCE_TERM}", _I),
    re.compile(
        r"\bmust\s+(?:possess|hold|have|maintain)\b"
        r"(?:(?!\bability\b|\bable\b|\bobtain|\beligib)[^.\n]){0,60}?\bclearance\b", _I),
]
_CLEARANCE_RE = re.compile(
    r"\b(?:(?:top\s+secret|secret|security|dod|government|federal)\s+clearance"
    r"|ts\s*[/-]\s*sci|top\s+secret|polygraph"
    r"|clearance\s+(?:eligib\w+|required)"
    r"|(?:obtain|eligib\w+\s+for|qualify\s+for)\b[^.\n]{0,40}?clearance)", _I)

_CITIZENSHIP_RE = re.compile(
    r"\b(?:u\.?\s?s\.?|united\s+states|american)\s+citizen(?:s|ship)?\b(?!\s+status)"
    r"|\bmust\s+be\s+a\s+(?:u\.?\s?s\.?\s+)?citizen\b", _I)

_SPONSOR_RES = [
    re.compile(
        r"\b(?:will\s+not|won't|cannot|can\s?not|can't|unable\s+to|not\s+able\s+to|"
        r"does\s+not|doesn't|do\s+not|don't|is\s+not\s+(?:able|willing)\s+to|not\s+(?:offer|provide))\s+"
        r"(?:(?!require|need)[\w-]+[\s,]+){0,4}?sponsor", _I),
    re.compile(r"\bno\s+(?:visa\s+|immigration\s+|employment\s+)?sponsorship", _I),
    re.compile(
        r"\bwithout\s+(?:the\s+need\s+(?:for|of)\s+)?"
        r"(?:(?:visa|immigration|employer|employment|current\s+or\s+future)\s+)*sponsorship", _I),
    re.compile(r"\bsponsorship\s+(?:(?:is|are)\s+)?(?:not\s+(?:available|offered|provided)|unavailable)", _I),
]

# Clear positive statements. A hit counts only when no negation sits right before it and the sentence is not
# "do not require sponsorship" (that candidate is not asking for one).
_NOT_REQUIRING_RE = re.compile(r"\b(?:require|requires|requiring|need|needs|needing)\b[^.\n]{0,50}?sponsor", _I)
_SPONSORS_RES = [
    re.compile(r"\b(?:visa\s+|immigration\s+|work\s+visa\s+)?sponsorship\s+(?:(?:is|are)\s+)?"
               r"(?:available|offered|provided|possible)", _I),
    re.compile(r"\bwe\s+(?:will|can|do|may|also|are\s+(?:able|willing|happy|open|glad)\s+to)\s+"
               r"(?:also\s+)?(?:provide\s+|offer\s+)?(?:\w+\s+)?sponsor", _I),
    re.compile(r"\bwe\s+(?:sponsor|offer\s+(?:visa\s+)?sponsorship|provide\s+(?:visa\s+)?sponsorship)", _I),
    re.compile(r"\bh-?\s?1\s?b\s+(?:visa\s+)?sponsorship", _I),
    re.compile(r"\b(?:will|can|able\s+to|happy\s+to|willing\s+to)\s+sponsor\s+(?:\w+\s+){0,2}"
               r"(?:visas?|work\s+(?:visas?|authorization|permits?)|h-?1b)", _I),
    re.compile(r"\bstem[\s-]+opt\b", _I),
    re.compile(r"\b(?:opt|cpt)(?:\s*(?:/|,|and|or|&)\s*(?:stem\s+)?(?:opt|cpt))*\s+(?:students?\s+|candidates?\s+|holders?\s+)?"
               r"(?:are\s+|is\s+)?(?:welcome|accepted|eligible|ok)\b", _I),
    re.compile(r"\b(?:welcome|accept|support|consider)s?\s+(?:candidates\s+(?:on|with)\s+)?(?:f-?1\s+)?"
               r"(?:stem\s+)?(?:opt|cpt)\b", _I),
]
_NEGATION_BEFORE_RE = re.compile(r"\b(?:no|not|never|cannot|can't|won't|don't|doesn't|without)\b[^.\n]{0,25}$", _I)


def _sponsors(text: str) -> bool:
    text = _NOT_REQUIRING_RE.sub(" ", text)
    for rx in _SPONSORS_RES:
        for m in rx.finditer(text):
            if not _NEGATION_BEFORE_RE.search(text[max(0, m.start() - 30):m.start()]):
                return True
    return False

_PHD = r"ph\.?\s?d\b\.?"
_PHD_RES = [
    re.compile(
        rf"(?<!\bor\s)(?<!/)\b{_PHD}(?:\s+(?:degree|candidate))?"
        r"(?:\s+in\s+(?:(?!preferred|or\b|plus|desired|ideal|master|\bms\b)[\w/&-]+[\s,]+){1,6}?|\s+)"
        r"(?:is\s+|are\s+)?(?:required|mandatory)\b", _I),
    re.compile(
        rf"\b(?:requires?|must\s+have|must\s+hold|need)\s+(?:an?\s+)?(?:current\s+)?{_PHD}(?!\s*(?:/|or\b))", _I),
]


def tag(text: str) -> list[str]:
    t = text or ""
    out = []
    if any(r.search(t) for r in _ACTIVE_RES):
        out.append("clearance_active")
    elif _CLEARANCE_RE.search(t):
        out.append("clearance")
    if _CITIZENSHIP_RE.search(t):
        out.append("citizenship")
    if any(r.search(t) for r in _SPONSOR_RES):
        out.append("no_sponsorship")
    if any(r.search(t) for r in _PHD_RES):
        out.append("phd_required")
    if "no_sponsorship" not in out and _sponsors(t):  # a negative statement always wins
        out.append("sponsors")
    return out


_NO_FLAGS = {"no_sponsorship", "citizenship", "clearance_active", "sponsorship:no"}
_YES_FLAGS = {"sponsors", "sponsorship:yes"}


def visa_status(flags_text) -> str:
    """"no" when the posting rules out a candidate who needs sponsorship (no sponsorship, citizens only, active
    clearance, or a source's sponsorship:no), "sponsors" on a clear yes, else "unknown". Negative wins."""
    if isinstance(flags_text, (list, tuple, set)):
        parts = [str(f) for f in flags_text]
    else:
        parts = re.split(r"[,;\s]+", str(flags_text or ""))
    have = {p.strip().lower() for p in parts if p.strip()}
    if have & _NO_FLAGS:
        return "no"
    if have & _YES_FLAGS:
        return "sponsors"
    return "unknown"
