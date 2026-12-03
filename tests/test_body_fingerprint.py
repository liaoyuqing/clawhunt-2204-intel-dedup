"""Whitespace/punctuation normalisation behind body_sha256."""

from __future__ import annotations

import hashlib

import pytest

from intel_dedup import body_sha256, normalize_body_text, url_hash

EQUIVALENT_PAIRS = [
    ("会员空间，平台。", "会员空间平台"),
    ("Hello, world!", "Helloworld"),
    ("a b" + chr(10) + chr(9) + "c", "abc"),
    ("中文" + chr(0x3000) + "全角空格", "中文全角空格"),
    ("A-1/B_2", "A1B2"),
    ("价格：1,200 元（含税）", "价格1200元含税"),
    ("  leading and trailing  ", "leadingandtrailing"),
]


@pytest.mark.parametrize("left,right", EQUIVALENT_PAIRS)
def test_whitespace_and_punctuation_variants_share_a_hash(left, right):
    assert normalize_body_text(left) == normalize_body_text(right)
    assert body_sha256(left) == body_sha256(right)


def test_normalised_text_keeps_letters_digits_and_cjk():
    assert normalize_body_text("会员空间 2026 v1.2") == "会员空间2026v12"


def test_letter_case_is_significant():
    assert body_sha256("ABC") != body_sha256("abc")


def test_hash_is_sha256_of_the_normalised_text():
    text = "会员空间，平台。"
    expected = hashlib.sha256("会员空间平台".encode("utf-8")).hexdigest()
    assert body_sha256(text) == expected
    assert len(body_sha256(text)) == 64


def test_empty_body_hashes_the_empty_string():
    assert normalize_body_text("") == ""
    assert normalize_body_text("  ,.;;  ") == ""
    assert body_sha256("") == hashlib.sha256(b"").hexdigest()


def test_url_hash_is_sha256_of_the_canonical_url():
    url = "https://news.example.com/a?id=7"
    assert url_hash(url) == hashlib.sha256(url.encode("utf-8")).hexdigest()
    assert len(url_hash(url)) == 64
    assert url_hash(url) != url_hash(url + "/b")
