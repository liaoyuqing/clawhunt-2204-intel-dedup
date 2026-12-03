"""Extraction of the canonical link element from page HTML."""

from __future__ import annotations

from html.parser import HTMLParser
from typing import List, Optional


class _CanonicalParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() != "link":
            return
        values = {name.lower(): (value or "") for name, value in attrs}
        rel = values.get("rel", "").lower().split()
        href = values.get("href", "").strip()
        if "canonical" in rel and href:
            self.hrefs.append(href)

    handle_startendtag = handle_starttag


def extract_canonical_href(html: Optional[str]) -> Optional[str]:
    """Return the first canonical href, or None when absent."""
    if not html:
        return None
    parser = _CanonicalParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return None
    return parser.hrefs[0] if parser.hrefs else None
