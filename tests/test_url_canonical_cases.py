"""AC1: every row of the URL case table canonicalises to its expected value."""

from __future__ import annotations

from collections import Counter

import pytest

from intel_dedup import canonicalize_url
from tests.url_case_table import CATEGORIES, URL_CASES


@pytest.mark.parametrize(
    "case_id,category,url,expected",
    URL_CASES,
    ids=[row[0] for row in URL_CASES],
)
def test_url_case(case_id, category, url, expected):
    assert canonicalize_url(url) == expected


def test_table_has_at_least_thirty_cases():
    assert len(URL_CASES) >= 30


def test_table_covers_every_required_category():
    counts = Counter(row[1] for row in URL_CASES)
    assert set(counts) == set(CATEGORIES)
    assert min(counts.values()) >= 2, counts


def test_case_ids_are_unique():
    ids = [row[0] for row in URL_CASES]
    assert len(ids) == len(set(ids))


def test_canonicalisation_is_idempotent():
    for case_id, _category, url, _expected in URL_CASES:
        once = canonicalize_url(url)
        assert canonicalize_url(once) == once, case_id


def test_custom_tracking_rule_extends_defaults():
    from intel_dedup import TrackingParams

    rules = TrackingParams.with_extra(exact=["hmsr", "hmpl"])
    url = "https://news.example.com/a?hmsr=wx&hmpl=1&utm_source=x&keep=1"
    assert canonicalize_url(url, tracking=rules) == "https://news.example.com/a?keep=1"
    # the default rule set leaves the two custom names in place
    assert canonicalize_url(url) == "https://news.example.com/a?hmpl=1&hmsr=wx&keep=1"


def test_unsupported_scheme_is_rejected():
    for bad in ("mailto:someone@example.com", "ftp://files.example.com/a", "not a url"):
        with pytest.raises(ValueError):
            canonicalize_url(bad)
