"""Negative controls: deliberately naive implementations must fail.

These tests exist so the suite cannot pass by accident.  Each naive function
below is a plausible shortcut; every one of them is asserted to disagree with
the recorded expected output on at least one case.
"""

from __future__ import annotations

import hashlib
import re
import string
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pytest

import intel_dedup.dedup as dedup_module
from intel_dedup import IntelStore, canonicalize_url, extract_canonical_href
from tests.url_case_table import URL_CASES

BODY_A = "会员空间平台发布第一期情报简报，覆盖三十家会员企业。"
BODY_A_VARIANT = "会员空间平台发布第一期情报简报， 覆盖三十家会员企业！"
PAGE = "https://news.example.com/a?utm_source=wx&id=7"
FOREIGN_HTML = '<html><head><link rel="canonical" href="https://other.example.net/story/9"></head></html>'


def naive_lowercase_whole_url(url: str) -> str:
    return url.strip().lower()


def naive_no_query_sort(url: str) -> str:
    split = urlsplit(url.strip())
    return urlunsplit((split.scheme.lower(), split.netloc.lower(), split.path, split.query, ""))


def naive_utm_only(url: str) -> str:
    split = urlsplit(url.strip())
    kept = [
        (key, value)
        for key, value in parse_qsl(split.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    return urlunsplit((split.scheme.lower(), split.netloc.lower(), split.path, urlencode(kept), ""))


_PORT = re.compile(r":\d+")


def naive_drop_every_port(url: str) -> str:
    split = urlsplit(url.strip())
    return urlunsplit((split.scheme.lower(), _PORT.sub("", split.netloc.lower()), split.path, split.query, ""))


def naive_replace_double_slash(url: str) -> str:
    return url.replace("//", "/")


def naive_trust_any_canonical(url: str, html=None, **_kwargs) -> str:
    href = extract_canonical_href(html) if html else None
    return canonicalize_url(href) if href else canonicalize_url(url)


def naive_whitespace_only_body(text: str) -> str:
    return "".join(text.split())


def naive_ascii_only_punctuation(text: str) -> str:
    return "".join(ch for ch in text if not ch.isspace() and ch not in string.punctuation)


NAIVE_URL_IMPLEMENTATIONS = [
    naive_lowercase_whole_url,
    naive_no_query_sort,
    naive_utm_only,
    naive_drop_every_port,
    naive_replace_double_slash,
]


def mismatches(implementation) -> list:
    return [
        case_id
        for case_id, _category, url, expected in URL_CASES
        if implementation(url) != expected
    ]


@pytest.mark.parametrize(
    "implementation", NAIVE_URL_IMPLEMENTATIONS, ids=lambda fn: fn.__name__
)
def test_naive_url_implementation_fails_at_least_one_case(implementation):
    failed = mismatches(implementation)
    assert failed, implementation.__name__ + " passed every case and proves nothing"


TRAPS = [
    ("c01", naive_lowercase_whole_url),
    ("c03", naive_lowercase_whole_url),
    ("o01", naive_no_query_sort),
    ("o02", naive_no_query_sort),
    ("t03", naive_utm_only),
    ("t04", naive_utm_only),
    ("p03", naive_drop_every_port),
    ("s01", naive_replace_double_slash),
]


@pytest.mark.parametrize("case_id,implementation", TRAPS, ids=[t[0] + "-" + t[1].__name__ for t in TRAPS])
def test_named_trap_is_caught(case_id, implementation):
    row = next(item for item in URL_CASES if item[0] == case_id)
    assert implementation(row[2]) != row[3]


def test_naive_canonical_trust_leaks_a_foreign_host():
    assert canonicalize_url(PAGE, FOREIGN_HTML, allowed_hosts=["news.example.com"]) == (
        "https://news.example.com/a?id=7"
    )
    assert naive_trust_any_canonical(PAGE, FOREIGN_HTML) == "https://other.example.net/story/9"


def _digest(normalize):
    def _hash(text: str) -> str:
        return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()

    return _hash


@pytest.mark.parametrize(
    "normalize",
    [naive_whitespace_only_body, naive_ascii_only_punctuation],
    ids=lambda fn: fn.__name__,
)
def test_naive_body_normalisation_creates_two_entries(monkeypatch, normalize):
    monkeypatch.setattr(dedup_module, "compute_body_hash", _digest(normalize))
    store = IntelStore()
    first = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A
    )
    second = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_A_VARIANT
    )
    assert first.created is True
    assert second.created is True, normalize.__name__ + " merged two different fingerprints"
    assert len(store) == 2


def test_real_rules_merge_the_same_pair_of_pages():
    store = IntelStore()
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A)
    second = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_A_VARIANT
    )
    assert second.created is False
    assert second.reason == "same_body"
    assert len(store) == 1
