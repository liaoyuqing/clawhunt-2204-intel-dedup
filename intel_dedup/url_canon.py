"""URL normalisation used before writing a row to intel_raw_pages.

Pipeline, in order:

1. lower-case scheme and host, drop the default port (80 for http, 443 for
   https), drop user info and a trailing dot on the host;
2. collapse repeated path slashes, normalise percent escapes, percent-encode
   non-ASCII code points, strip the trailing slash unless the path is root;
3. drop the fragment;
4. drop tracking parameters, sort the remaining parameters by name (a stable
   sort, so repeated names keep their original order) and re-encode them;
5. when page HTML declares a rel=canonical link whose host is whitelisted,
   canonicalise that URL instead of the input URL.

Percent escapes are decoded only for unreserved characters (A-Z a-z 0-9 - . _ ~)
and every surviving escape is upper-cased, so %7e and ~ converge while %2F
stays escaped.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit

from .canonical import extract_canonical_href
from .tracking import DEFAULT_TRACKING, TrackingParams

DEFAULT_PORTS = {"http": 80, "https": 443}
UNRESERVED = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
)
PATH_SAFE = "/%:@!$&'()*+,;=-._~"

_MULTI_SLASH = re.compile(r"/{2,}")
_PERCENT = re.compile(r"%([0-9A-Fa-f]{2})")


def normalize_percent_encoding(text: str) -> str:
    """Decode escapes of unreserved characters, upper-case the others."""

    def _repl(match) -> str:
        char = chr(int(match.group(1), 16))
        if char in UNRESERVED:
            return char
        return "%" + match.group(1).upper()

    return _PERCENT.sub(_repl, text)


def _normalize_path(path: str) -> str:
    path = normalize_percent_encoding(path)
    path = quote(path, safe=PATH_SAFE, encoding="utf-8", errors="strict")
    path = _MULTI_SLASH.sub("/", path)
    if not path.startswith("/"):
        path = "/" + path
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/") or "/"
    return path


def _normalize_query(query: str, tracking: TrackingParams) -> str:
    pairs = list(parse_qsl(query, keep_blank_values=True))
    pairs = [(k, v) for k, v in pairs if not tracking.is_tracking(k)]
    pairs.sort(key=lambda kv: kv[0])
    return urlencode(pairs, doseq=False, quote_via=quote, safe="")


def _normalize_netloc(scheme: str, split) -> str:
    host = split.hostname
    if not host:
        raise ValueError("absolute URL with a host is required")
    host = host.rstrip(".")
    try:
        port = split.port
    except ValueError as exc:
        raise ValueError("invalid port in URL") from exc
    if port is not None and port == DEFAULT_PORTS.get(scheme):
        port = None
    if ":" in host:
        host = "[" + host + "]"
    return host if port is None else host + ":" + str(port)


def _canonicalize_raw(url: str, tracking: TrackingParams) -> str:
    split = urlsplit(url.strip())
    scheme = split.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise ValueError("unsupported URL scheme: " + repr(scheme))
    netloc = _normalize_netloc(scheme, split)
    path = _normalize_path(split.path)
    query = _normalize_query(split.query, tracking)
    result = scheme + "://" + netloc + path
    if query:
        result = result + "?" + query
    return result


def _normalize_allowed_hosts(hosts: Optional[Iterable[str]]) -> Optional[frozenset]:
    if hosts is None:
        return None
    return frozenset(
        str(h).strip().lower().rstrip(".") for h in hosts if str(h).strip()
    )


def canonicalize_url(
    url: str,
    html: Optional[str] = None,
    *,
    allowed_hosts: Optional[Iterable[str]] = None,
    tracking: Optional[TrackingParams] = None,
    base_url: Optional[str] = None,
) -> str:
    """Return the canonical form of url.

    html is the page source; when it declares a canonical link whose host is
    inside allowed_hosts that target wins.  Without allowed_hosts only the
    page's own host is trusted.  A canonical target on any other host is
    ignored and the original URL is canonicalised.
    """
    rules = tracking or DEFAULT_TRACKING
    page_url = _canonicalize_raw(url, rules)
    if not html:
        return page_url

    href = extract_canonical_href(html)
    if not href:
        return page_url

    target = urljoin(base_url or page_url, href)
    target_host = (urlsplit(target).hostname or "").rstrip(".").lower()
    allowed = _normalize_allowed_hosts(allowed_hosts)
    if allowed is None:
        allowed = frozenset({(urlsplit(page_url).hostname or "").rstrip(".").lower()})
    if not target_host or target_host not in allowed:
        return page_url
    try:
        return _canonicalize_raw(target, rules)
    except ValueError:
        return page_url
