"""AC2: a rel=canonical target on a non-whitelisted host is ignored."""

from __future__ import annotations

import pytest

from intel_dedup import canonicalize_url, extract_canonical_href

PAGE = "https://news.example.com/a?utm_source=wx&id=7"
LOCAL = "https://news.example.com/a?id=7"


def page_html(target: str, rel: str = "canonical") -> str:
    return (
        "<!doctype html><html><head><title>t</title>"
        '<link rel="' + rel + '" href="' + target + '">'
        "</head><body><p>body</p></body></html>"
    )


def test_foreign_canonical_is_ignored_with_explicit_whitelist():
    html = page_html("https://other.example.net/story/9")
    result = canonicalize_url(PAGE, html, allowed_hosts=["news.example.com"])
    assert result == LOCAL
    assert "other.example.net" not in result


def test_foreign_canonical_is_ignored_with_default_whitelist():
    html = page_html("https://other.example.net/story/9")
    assert canonicalize_url(PAGE, html) == LOCAL


def test_same_host_canonical_is_adopted():
    html = page_html("https://news.example.com/story/9?utm_campaign=x#top")
    assert canonicalize_url(PAGE, html) == "https://news.example.com/story/9"


def test_whitelisted_second_host_is_adopted():
    html = page_html("https://mirror.example.org/story/9")
    result = canonicalize_url(
        PAGE, html, allowed_hosts=["news.example.com", "mirror.example.org"]
    )
    assert result == "https://mirror.example.org/story/9"


def test_relative_canonical_is_resolved_against_the_page_url():
    html = page_html("../story/9")
    assert canonicalize_url(PAGE, html) == "https://news.example.com/story/9"


def test_protocol_relative_canonical_keeps_page_scheme():
    html = page_html("//news.example.com/story/9")
    assert canonicalize_url(PAGE, html) == "https://news.example.com/story/9"


def test_rel_tokens_are_case_insensitive_and_space_separated():
    html = page_html("https://news.example.com/story/9", rel="Canonical alternate")
    assert canonicalize_url(PAGE, html) == "https://news.example.com/story/9"


def test_page_without_canonical_is_only_normalised():
    html = "<html><head><meta charset='utf-8'></head><body>x</body></html>"
    assert canonicalize_url(PAGE, html) == LOCAL


def test_non_http_canonical_target_is_ignored():
    html = page_html("javascript:alert(1)")
    assert canonicalize_url(PAGE, html, allowed_hosts=["news.example.com"]) == LOCAL


def test_first_canonical_link_wins():
    html = (
        "<html><head>"
        '<link rel="canonical" href="https://news.example.com/first">'
        '<link rel="canonical" href="https://news.example.com/second">'
        "</head></html>"
    )
    assert canonicalize_url(PAGE, html) == "https://news.example.com/first"


def test_extract_canonical_href_returns_none_when_absent():
    assert extract_canonical_href(None) is None
    assert extract_canonical_href("<html><body>no head</body></html>") is None


def test_foreign_canonical_does_not_leak_into_url_hash():
    from intel_dedup import url_hash

    html = page_html("https://other.example.net/story/9")
    ignored = canonicalize_url(PAGE, html, allowed_hosts=["news.example.com"])
    assert url_hash(ignored) == url_hash(LOCAL)
    assert url_hash(ignored) != url_hash("https://other.example.net/story/9")
