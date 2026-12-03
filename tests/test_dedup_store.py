"""AC3 and the 90-day body window."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from intel_dedup import IntelStore

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
BODY_A = "会员空间平台发布第一期情报简报，覆盖三十家会员企业。"
BODY_A_VARIANT = "会员空间平台发布第一期情报简报， 覆盖三十家会员企业！"


def make_store(**kwargs) -> IntelStore:
    return IntelStore(**kwargs)


def test_whitespace_and_punctuation_variants_create_one_entry():
    store = make_store()
    first = store.ingest(
        org_id="org-1",
        site_id="site-1",
        url="https://news.example.com/a?id=1",
        body_text=BODY_A,
        now=T0,
    )
    second = store.ingest(
        org_id="org-1",
        site_id="site-1",
        url="https://news.example.com/b?id=2",
        body_text=BODY_A_VARIANT,
        now=T0 + timedelta(hours=2),
    )
    assert first.created is True
    assert second.created is False
    assert second.reason == "same_body"
    assert second.page_id == first.page_id
    assert len(store) == 1
    page = store.get(first.page_id)
    assert [ref.kind for ref in page.sources] == ["original", "same_body"]
    assert page.sources[1].canonical_url == "https://news.example.com/b?id=2"


def test_different_body_creates_a_second_entry():
    store = make_store()
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    other = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text="完全不同的一段正文。", now=T0
    )
    assert other.created is True
    assert other.reason == "created"
    assert len(store) == 2


def test_tracking_variants_of_one_url_are_the_same_entry():
    store = make_store()
    first = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/a?id=1&utm_source=wx", body_text=BODY_A, now=T0
    )
    second = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/a?utm_medium=x&id=1#top", body_text=BODY_A, now=T0
    )
    assert first.created is True
    assert second.created is False
    assert second.reason == "duplicate_url"
    assert second.page_id == first.page_id
    assert len(store) == 1


def test_body_window_keeps_matches_inside_ninety_days():
    store = make_store()
    first = store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    later = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_A_VARIANT,
        now=T0 + timedelta(days=89),
    )
    assert later.created is False
    assert later.page_id == first.page_id


def test_body_window_expires_after_ninety_days():
    store = make_store()
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    later = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_A_VARIANT,
        now=T0 + timedelta(days=91),
    )
    assert later.created is True
    assert later.reason == "created"
    assert len(store) == 2


def test_body_dedup_is_scoped_to_site():
    store = make_store()
    store.ingest(org_id="o", site_id="site-1", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    other_site = store.ingest(
        org_id="o", site_id="site-2", url="https://mirror.example.org/a", body_text=BODY_A_VARIANT, now=T0
    )
    assert other_site.created is True
    assert len(store) == 2


def test_soft_deleted_entry_does_not_absorb_new_pages():
    store = make_store()
    first = store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    store.soft_delete(first.page_id, now=T0)
    again = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_A_VARIANT, now=T0
    )
    assert again.created is True
    assert again.page_id != first.page_id


def test_url_dedup_has_no_window_by_default():
    store = make_store()
    first = store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A, now=T0)
    late = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY_A,
        now=T0 + timedelta(days=400),
    )
    assert late.created is False
    assert late.reason == "duplicate_url"
    assert late.page_id == first.page_id


def test_empty_body_never_merges_two_pages():
    store = make_store()
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text="   ", now=T0)
    second = store.ingest(org_id="o", site_id="s", url="https://news.example.com/b", body_text="", now=T0)
    assert second.created is True
    assert len(store) == 2


def test_disallowed_canonical_does_not_change_the_stored_hash():
    store = make_store(allowed_hosts=["news.example.com"])
    html = '<html><head><link rel="canonical" href="https://other.example.net/x"></head></html>'
    result = store.ingest(
        org_id="o", site_id="s", url="https://news.example.com/a?utm_source=wx",
        html=html, body_text=BODY_A, now=T0,
    )
    page = store.get(result.page_id)
    assert page.canonical_url == "https://news.example.com/a"
    assert page.sources[0].kind == "original"


def test_entry_columns_are_populated():
    store = make_store()
    result = store.ingest(
        org_id="org-9", site_id="site-9", url="https://news.example.com/a",
        body_text=BODY_A, created_by="reporter-1", now=T0,
    )
    page = store.get(result.page_id)
    assert page.org_id == "org-9"
    assert page.site_id == "site-9"
    assert page.created_by == "reporter-1"
    assert page.deleted_at is None
    assert len(page.id) == 36
    assert len(page.url_hash) == 64
    assert len(page.body_sha256) == 64
    assert page.updated_at == T0
