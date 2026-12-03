"""Fingerprint helpers: URL hash and exact body hash.

normalize_body_text keeps only alphanumeric characters, which covers Latin
letters, digits and CJK ideographs while dropping whitespace, ASCII
punctuation and CJK punctuation.  The result is case sensitive on purpose:
two pages that differ in letter case are different bodies.
"""

from __future__ import annotations

import hashlib


def normalize_body_text(text: str) -> str:
    """Drop whitespace and punctuation, keep letters, digits and CJK."""
    if not text:
        return ""
    return "".join(ch for ch in text if ch.isalnum())


def body_sha256(text: str) -> str:
    """SHA-256 of the punctuation/whitespace-free body."""
    return hashlib.sha256(normalize_body_text(text).encode("utf-8")).hexdigest()


def url_hash(canonical_url: str) -> str:
    """SHA-256 of the canonical URL string."""
    return hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
