"""config/search.yaml: the shipped defaults load, a bad file gives a clear error, an empty role-noun list is allowed."""

from __future__ import annotations

import pytest
import yaml

from jobbot import config, filters
from jobbot.text import word_regex


def _good() -> dict:
    return yaml.safe_load(config.SEARCH_FILE.read_text(encoding="utf-8"))


def _write(tmp_path, data) -> object:
    p = tmp_path / "search.yaml"
    p.write_text(yaml.safe_dump(data) if not isinstance(data, str) else data, encoding="utf-8")
    return p


def test_shipped_defaults_load_and_feed_module_names():
    data = config.load_search()
    assert "Machine Learning Engineer" in data["keywords"]
    assert config.KEYWORDS == data["keywords"]
    assert config.LOCAL_TZ == "America/New_York"
    assert filters.EXCLUDE_TITLE_TERMS == data["exclude_title_terms"]
    assert filters.DOMAIN_PREFIX_KEYWORDS == data["domain_prefix"]


def test_missing_file_is_a_clear_error(tmp_path):
    with pytest.raises(config.SearchConfigError, match="cannot read"):
        config.load_search(tmp_path / "nope.yaml")


@pytest.mark.parametrize("mutate,message", [
    (lambda d: d.pop("keywords"), "keywords must be a list"),
    (lambda d: d.update(keywords=[]), "keywords must not be empty"),
    (lambda d: d.update(big_tech="Google"), "big_tech must be a list"),
    (lambda d: d.update(domain_prefix=["ok", 5]), "non-empty text"),
    (lambda d: d.update(local_tz="Mars/Base"), "not a known time zone"),
])
def test_bad_values_name_the_problem(tmp_path, mutate, message):
    data = _good()
    mutate(data)
    with pytest.raises(config.SearchConfigError, match=message):
        config.load_search(_write(tmp_path, data))


def test_not_yaml_or_not_a_mapping(tmp_path):
    with pytest.raises(config.SearchConfigError, match="mapping"):
        config.load_search(_write(tmp_path, "- just\n- a list\n"))
    with pytest.raises(config.SearchConfigError, match="not valid YAML"):
        config.load_search(_write(tmp_path, "keywords: [unclosed\n"))


def test_nursing_style_config_loads(tmp_path):
    data = _good()
    data.update(keywords=["Registered Nurse"], domain_prefix=["registered nurse"], domain_words=["rn"],
                role_nouns_prefix=[], role_nouns_words=[], exclude_title_terms=["senior"])
    loaded = config.load_search(_write(tmp_path, data))
    assert loaded["keywords"] == ["Registered Nurse"] and loaded["role_nouns_prefix"] == []


def test_empty_term_list_never_matches():
    assert word_regex([]).search("anything at all") is None


def test_regions_default_and_validation(tmp_path):
    data = _good()
    assert config.load_search(_write(tmp_path, data))["target_regions"] == ["us"]
    data.pop("target_regions", None)
    data.pop("countries", None)
    out = config.load_search(_write(tmp_path, data))
    assert out["target_regions"] == ["us"] and out["countries"] == []
    data.update(target_regions=["Europe", "US"], countries=["Canada"])
    out = config.load_search(_write(tmp_path, data))
    assert out["target_regions"] == ["europe", "us"] and out["countries"] == ["canada"]
    data.update(target_regions=["mars"])
    with pytest.raises(config.SearchConfigError, match="target_regions"):
        config.load_search(_write(tmp_path, data))
    data.update(target_regions=[], countries=[])
    with pytest.raises(config.SearchConfigError, match="some location"):
        config.load_search(_write(tmp_path, data))


def test_countries_allow_list_in_location_filter(monkeypatch):
    monkeypatch.setattr(config, "TARGET_REGIONS", ())
    monkeypatch.setattr(config, "COUNTRIES", ("canada", "toronto"))
    monkeypatch.setattr(filters, "COUNTRIES_RE", word_regex(["canada", "toronto"]))
    assert filters._is_target_location("Toronto, ON")
    assert filters._is_target_location("Remote - Canada")
    assert filters._is_target_location("Remote")
    assert not filters._is_target_location("San Francisco, CA")
    assert not filters._is_target_location("London, United Kingdom")
    assert filters.location_region("Toronto, Canada") == "countries"
    monkeypatch.setattr(config, "TARGET_REGIONS", ("us",))
    assert filters._is_target_location("San Francisco, CA")
    assert filters.location_region("Toronto | Austin, TX") == "us, countries"


def test_scope_settings_default_and_validation(tmp_path):
    data = _good()
    data.pop("max_years_experience", None)
    data.pop("drop_institutions", None)
    out = config.load_search(_write(tmp_path, data))
    assert out["max_years_experience"] == 2 and out["drop_institutions"] is True
    data.update(max_years_experience=5, drop_institutions=False)
    out = config.load_search(_write(tmp_path, data))
    assert out["max_years_experience"] == 5 and out["drop_institutions"] is False
    for bad in ({"max_years_experience": "3"}, {"max_years_experience": -1}, {"max_years_experience": True},
                {"drop_institutions": "no"}):
        with pytest.raises(config.SearchConfigError):
            config.load_search(_write(tmp_path, {**data, **bad}))


def test_scope_settings_change_the_filters(monkeypatch):
    base = config.search()
    hospital = {"company": "Mercy General Hospital", "title": "x"}
    assert filters.match_type(hospital, filters.get_matcher()) is None
    assert not filters._is_entry_level("Engineer", "Requires 4+ years of experience")
    monkeypatch.setattr(config, "_SEARCH", {**base, "drop_institutions": False, "max_years_experience": 5})
    assert filters.match_type(hospital, filters.get_matcher()) == "unlisted"
    assert filters._is_entry_level("Engineer", "Requires 4+ years of experience")
