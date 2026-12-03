"""In-memory stand-in for the intel_raw_pages table.

Two de-duplication rules run before a row is inserted:

* url_hash - SHA-256 of the canonical URL.  A repeat URL never creates a new
  row; the new sighting is appended to the existing row as a source.
* body_sha256 - SHA-256 of the punctuation/whitespace-free body.  When an
  entry seen within the last 90 days has the same body hash, no new row is
  created; the new URL is appended to that entry as a same-body source.

The store is deliberately pure Python so the rules can be unit tested without
PostgreSQL.  The docstring of IntelStore.ingest names the columns it maps to.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Tuple

from .fingerprint import body_sha256 as compute_body_hash
from .fingerprint import normalize_body_text
from .fingerprint import url_hash as compute_url_hash
from .tracking import DEFAULT_TRACKING, TrackingParams
from .url_canon import canonicalize_url

BODY_WINDOW_DAYS = 90

REASON_CREATED = "created"
REASON_DUPLICATE_URL = "duplicate_url"
REASON_SAME_BODY = "same_body"


@dataclass
class SourceRef:
    """One sighting of an entry: the URL it arrived under."""

    url: str
    canonical_url: str
    kind: str
    seen_at: datetime


@dataclass
class IntelRawPage:
    id: str
    org_id: str
    site_id: str
    url: str
    canonical_url: str
    url_hash: str
    body_sha256: str
    body_text: str
    sources: List[SourceRef] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str = "system"
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


@dataclass
class IngestResult:
    created: bool
    page_id: str
    reason: str
    entry_count: int


class IntelStore:
    """Applies URL and body de-duplication before inserting a page."""

    def __init__(
        self,
        *,
        body_window_days: int = BODY_WINDOW_DAYS,
        url_window_days: Optional[int] = None,
        tracking: Optional[TrackingParams] = None,
        allowed_hosts: Optional[Iterable[str]] = None,
    ) -> None:
        self.body_window_days = body_window_days
        self.url_window_days = url_window_days
        self.tracking = tracking or DEFAULT_TRACKING
        self.allowed_hosts = list(allowed_hosts) if allowed_hosts is not None else None
        self._pages: Dict[str, IntelRawPage] = {}
        # De-duplication is scoped per tenant and per site, so the same story
        # syndicated to two sites still yields one entry per site.
        self._by_url_hash: Dict[Tuple[str, str, str], str] = {}
        self._by_body_hash: Dict[Tuple[str, str, str], str] = {}

    def ingest(
        self,
        *,
        org_id: str,
        site_id: str,
        url: str,
        body_text: str = "",
        html: Optional[str] = None,
        created_by: str = "system",
        now: Optional[datetime] = None,
    ) -> IngestResult:
        """Insert one raw page, or fold it into an existing entry.

        Column mapping for intel_raw_pages: org_id, site_id, url,
        canonical_url, url_hash, body_sha256, body_text, created_at,
        created_by, updated_at, deleted_at.  id is a UUID string.
        """
        stamp = now or datetime.now(timezone.utc)
        canonical = canonicalize_url(
            url,
            html,
            allowed_hosts=self.allowed_hosts,
            tracking=self.tracking,
        )
        u_hash = compute_url_hash(canonical)

        duplicate = self._lookup(
            self._by_url_hash, (org_id, site_id, u_hash), stamp, self.url_window_days
        )
        if duplicate is not None:
            self._append_source(duplicate, url, canonical, "same_url", stamp)
            return IngestResult(
                created=False,
                page_id=duplicate.id,
                reason=REASON_DUPLICATE_URL,
                entry_count=len(self._pages),
            )

        b_hash = compute_body_hash(body_text)
        if normalize_body_text(body_text):
            match = self._lookup(
                self._by_body_hash,
                (org_id, site_id, b_hash),
                stamp,
                self.body_window_days,
            )
            if match is not None:
                match.body_text = match.body_text or body_text
                self._append_source(match, url, canonical, "same_body", stamp)
                return IngestResult(
                    created=False,
                    page_id=match.id,
                    reason=REASON_SAME_BODY,
                    entry_count=len(self._pages),
                )

        page = IntelRawPage(
            id=str(uuid.uuid4()),
            org_id=org_id,
            site_id=site_id,
            url=url,
            canonical_url=canonical,
            url_hash=u_hash,
            body_sha256=b_hash,
            body_text=body_text,
            created_at=stamp,
            created_by=created_by,
            updated_at=stamp,
        )
        page.sources.append(SourceRef(url, canonical, "original", stamp))
        self._pages[page.id] = page
        self._by_url_hash[(org_id, site_id, u_hash)] = page.id
        self._by_body_hash.setdefault((org_id, site_id, b_hash), page.id)
        return IngestResult(
            created=True,
            page_id=page.id,
            reason=REASON_CREATED,
            entry_count=len(self._pages),
        )

    def _lookup(
        self,
        index: Dict[Tuple[str, str, str], str],
        key: Tuple[str, str, str],
        now: datetime,
        window_days: Optional[int],
    ) -> Optional[IntelRawPage]:
        page_id = index.get(key)
        if page_id is None:
            return None
        page = self._pages[page_id]
        if page.is_deleted:
            return None
        if window_days is not None and now - page.created_at > timedelta(
            days=window_days
        ):
            return None
        return page

    def _append_source(
        self,
        page: IntelRawPage,
        url: str,
        canonical: str,
        kind: str,
        stamp: datetime,
    ) -> None:
        if any(ref.canonical_url == canonical for ref in page.sources):
            return
        page.sources.append(SourceRef(url, canonical, kind, stamp))
        page.updated_at = stamp

    def get(self, page_id: str) -> IntelRawPage:
        return self._pages[page_id]

    def soft_delete(self, page_id: str, now: Optional[datetime] = None) -> None:
        page = self._pages[page_id]
        page.deleted_at = now or datetime.now(timezone.utc)

    @property
    def pages(self) -> List[IntelRawPage]:
        ordered = sorted(
            self._pages.values(), key=lambda p: (p.created_at, p.id)
        )
        return ordered

    def __len__(self) -> int:
        return len(self._pages)
