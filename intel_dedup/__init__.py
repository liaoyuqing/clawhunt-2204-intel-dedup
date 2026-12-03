"""URL canonicalisation and exact body de-duplication for intel briefs.

Public surface:

* canonicalize_url - normalise a URL, optionally honouring a whitelisted
  rel=canonical declaration from the page HTML.
* TrackingParams - configurable tracking-parameter blacklist.
* normalize_body_text, body_sha256, url_hash - pure fingerprint helpers.
* IntelStore - in-memory stand-in for the intel_raw_pages table that applies
  both de-duplication rules before inserting a row.
"""

from .canonical import extract_canonical_href
from .dedup import (
    BODY_WINDOW_DAYS,
    IngestResult,
    IntelRawPage,
    IntelStore,
    SourceRef,
)
from .fingerprint import body_sha256, normalize_body_text, url_hash
from .tracking import DEFAULT_TRACKING, TrackingParams
from .url_canon import canonicalize_url, normalize_percent_encoding

__all__ = [
    "BODY_WINDOW_DAYS",
    "DEFAULT_TRACKING",
    "IngestResult",
    "IntelRawPage",
    "IntelStore",
    "SourceRef",
    "TrackingParams",
    "body_sha256",
    "canonicalize_url",
    "extract_canonical_href",
    "normalize_body_text",
    "normalize_percent_encoding",
    "url_hash",
]
