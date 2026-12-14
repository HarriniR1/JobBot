from __future__ import annotations

import json

import pytest

from scripts import learn_tools as lt


def proposal(tmp_path, items, **kw):
    p = tmp_path / "learn.json"
    p.write_text(json.dumps({"source": "Acme (Workday)", "items": items, **kw}), encoding="utf-8")
    return p


ITEMS = [
    {"question": "Preferred contact method", "answer": "Mobile phone", "kind": "new"},
    {"question": "Desired total compensation", "answer": "100000", "kind": "differs", "current": "95000"},
    {"question": "First name", "answer": "Jo", "kind": "known"},
    {"question": "Password", "answer": "hunter2", "kind": "new"},
    {"question": "Social Security Number", "answer": "123-45-6789", "kind": "new"},
    {"question": "Employee ID", "answer": "4400 1234 5678", "kind": "new"},
    {"question": "School not in the list", "answer": "Choose Other, then fill the rest", "kind": "new",
     "note": "form habit"},
]


def test_review_drops_sensitive_and_known(tmp_path):
    keep, dropped, text = lt.review(lt.load_proposal(proposal(tmp_path, ITEMS)))
    assert [k["question"] for k in keep] == ["Preferred contact method", "Desired total compensation",
                                             "School not in the list"]
    assert {q for q, _ in dropped} == {"Password", "Social Security Number", "Employee ID"}
    assert "1. [NEW] Preferred contact method -> Mobile phone" in text
    assert "(on file: 95000)" in text and "Already known: 1" in text and "sensitive): 3" in text
    assert "hunter2" not in text and "6789" not in text


def test_load_validates(tmp_path):
    with pytest.raises(lt.LearnError):
        lt.load_proposal(proposal(tmp_path, [{"question": "", "answer": "x"}]))
    with pytest.raises(lt.LearnError):
        lt.load_proposal(proposal(tmp_path, [{"question": "q", "answer": "x", "kind": "maybe"}]))


def test_parse_approve():
    assert lt.parse_approve("all", 3) == [1, 2, 3]
    assert lt.parse_approve("3,1,1", 3) == [1, 3]
    assert lt.parse_approve("all-except:2", 3) == [1, 3]
    with pytest.raises(lt.LearnError):
        lt.parse_approve("4", 3)


def test_merge_adds_and_replaces():
    bank = "# Bank\n\n## Desired total compensation\n95000\n\n## Are you 18?\nYes.\n"
    items = [{"question": "Desired total compensation", "answer": "100000"},
             {"question": "Preferred contact method", "answer": "Mobile phone"}]
    text, added, replaced = lt.merge_into_bank(bank, items)
    assert (added, replaced) == (1, 1)
    assert "## Desired total compensation\n100000\n\n## Are you 18?\nYes." in text
    assert text.endswith("## Preferred contact method\nMobile phone\n") and "95000" not in text


def test_apply_writes_only_approved(tmp_path, monkeypatch, capsys):
    bank = tmp_path / "answer_bank.md"
    bank.write_text("# Bank\n", encoding="utf-8")
    monkeypatch.setattr(lt, "bank_path", lambda: bank)
    p = proposal(tmp_path, ITEMS)
    assert lt.main(["apply", str(p), "--approve", "1", "--dry-run"]) == 0
    assert bank.read_text(encoding="utf-8") == "# Bank\n"
    assert lt.main(["apply", str(p), "--approve", "1,3"]) == 0
    text = bank.read_text(encoding="utf-8")
    assert "## Preferred contact method\nMobile phone" in text and "## School not in the list" in text
    assert "compensation" not in text and "Password" not in text
    assert lt.main(["propose", str(p)]) == 0
    assert p.with_suffix(".review.md").is_file()


@pytest.mark.parametrize("question", ["EIN", "National Insurance number", "NI number", "Work permit number",
                                      "Visa number", "Aadhaar", "PAN", "SIN", "Tax ID"])
def test_non_us_id_labels_are_not_learned(tmp_path, question):
    keep, dropped, _ = lt.review(lt.load_proposal(proposal(tmp_path, [
        {"question": question, "answer": "on file", "kind": "new"}])))
    assert not keep and dropped


def test_answers_are_scanned_and_headings_rejected(tmp_path):
    items = [
        {"question": "Anything else?", "answer": "My passport is X", "kind": "new"},
        {"question": "Notes", "answer": "# Injected heading", "kind": "new"},
        {"question": "# Heading question", "answer": "fine", "kind": "new"},
        {"question": "Preferred contact method", "answer": "Email", "kind": "new"},
    ]
    keep, dropped, _ = lt.review(lt.load_proposal(proposal(tmp_path, items)))
    assert [k["question"] for k in keep] == ["Preferred contact method"] and len(dropped) == 3
    with pytest.raises(lt.LearnError):
        lt.merge_into_bank("# Bank\n", [{"question": "Q", "answer": "# H", "kind": "new"}])


def test_eeo_questions_are_never_learned(tmp_path):
    eeo = [{"question": q, "answer": a, "kind": "differs", "current": "Decline to self-identify"} for q, a in (
        ("EEO: Gender", "Male"), ("Are you Hispanic or Latino?", "No"), ("Race", "Asian"),
        ("Veteran status", "I am not a veteran"), ("Disability status", "No"), ("Please self-identify", "x"))]
    ok = [{"question": "Do you have a preferred name?", "answer": "Yes", "kind": "new"},
          {"question": "Which combination of education and experience do you have?", "answer": "Bachelor's",
           "kind": "new"}]
    keep, dropped, text = lt.review(lt.load_proposal(proposal(tmp_path, eeo + ok)))
    assert [k["question"] for k in keep] == [o["question"] for o in ok]
    assert len(dropped) == len(eeo) and all("EEO" in why for _, why in dropped)
    assert "Male" not in text and "Asian" not in text
