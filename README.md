# intel-dedup

URL canonicalisation and exact body de-duplication for the intel-brief module.
The package answers three questions before a raw page becomes an intel entry:

1. what is the canonical form of this URL (`canonicalize_url`)?
2. may the page's `rel=canonical` target be trusted (`allowed_hosts` whitelist)?
3. is this body already stored within the last 90 days (`body_sha256`)?

Everything is pure Python 3.11+ with no runtime dependencies, so the rules are
testable without PostgreSQL, Redis or network access.

## Layout

```text
intel_dedup/
  url_canon.py     scheme/host/port/path/query/fragment normalisation
  canonical.py     canonical-link extraction from page HTML
  tracking.py      tracking-parameter rule set (exact names + prefixes)
  fingerprint.py   normalize_body_text / body_sha256 / url_hash
  dedup.py         IntelStore: url_hash and 90-day body de-duplication
tests/
  url_case_table.py            46-row expected-output table
  test_url_canonical_cases.py  AC1: every row, category coverage, idempotence
  test_rel_canonical.py        AC2: foreign canonical ignored
  test_body_fingerprint.py     whitespace/punctuation fingerprint equality
  test_dedup_store.py          AC3: one entry, 90-day window, site scope
  test_antipatterns.py         negative controls (naive implementations must fail)
  test_example_script.py       the README example still runs
tools/
  render_case_table.py         regenerates docs/case-table.md
  ac_evidence.py               regenerates docs/checks/ac-states.log
docs/
  case-table.md                46 cases: input, expected, actual, PASS/FAIL
  checks/ac-states.log         machine-readable AC evidence
  checks/pytest.log            raw pytest output
examples/usage.py              runnable example quoted below
```

## Requirements

- Python 3.11 or newer (developed and measured on 3.11.9)
- pytest 8.x for the test suite only; the package itself imports stdlib only

## Install and run

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Measured output of the full run recorded in `docs/checks/pytest.log`:

```text
105 passed in 0.34s
```

Regenerate the evidence artefacts (each exits 0 when every row matches):

```bash
python tools/render_case_table.py
python tools/ac_evidence.py
```

```text
cases=46 failures=0 table=case-table.md
rows=12 mismatched=[]
```

`ac_evidence.py` reads `docs/checks/pytest.log` as UTF-8 or UTF-16, so a
shell redirect that writes UTF-16 on Windows still produces the same rows.

## API

### canonicalize_url(url, html=None, *, allowed_hosts=None, tracking=None, base_url=None)

Normalisation order:

1. scheme and host lower-cased; default port dropped (80 on http, 443 on
   https); user info and a trailing dot in the host dropped;
2. repeated path slashes collapsed, percent escapes normalised (unreserved
   characters decoded, other escapes upper-cased), non-ASCII percent-encoded,
   trailing slash removed unless the path is root;
3. fragment dropped;
4. tracking parameters dropped, the rest sorted by name and re-encoded
   (stable sort, so a repeated name keeps its original order);
5. when `html` declares a canonical link whose host is inside
   `allowed_hosts`, that target is canonicalised and returned. Without
   `allowed_hosts` only the page's own host is trusted. Any other host is
   ignored and the input URL is canonicalised instead.

`TrackingParams` is frozen: `TrackingParams.with_extra(exact=[...], prefixes=[...])`
returns a rule set that adds to the defaults (utm_* prefix plus spm, from,
share, timestamp, fbclid, gclid, yclid, msclkid, mc_cid, mc_eid, _hsenc,
_hsmi, igshid, ref*, share_token, share_source, wt.mc_id, vero_id,
oly_anon_id, oly_enc_id).

### IntelStore.ingest(org_id, site_id, url, body_text, html=None, now=None)

Returns `IngestResult(created, page_id, reason, entry_count)` with `reason` one
of `created`, `duplicate_url`, `same_body`. The store keeps one row per
`(org_id, site_id, url_hash)` and one row per `(org_id, site_id, body_sha256)`
seen within 90 days; the second sighting is appended to `page.sources` as a
`same_url` or `same_body` reference instead of creating a row.

## Case table

46 cases in nine categories; `docs/case-table.md` is generated from the same
table the tests assert against, so input, expected value and actual value
cannot drift.

| category | cases | what it pins down |
| --- | --- | --- |
| tracking | 8 | utm_*, spm, from, share, timestamp, fbclid/gclid, case-insensitive names, all-param removal |
| case | 5 | scheme/host lower-cased, path and query value case preserved, trailing dot |
| port | 5 | 443 on https and 80 on http dropped, other ports kept |
| fragment | 4 | fragment always dropped, including `#` and `#frag?x=1` |
| order | 4 | parameters sorted by name, stable for repeated names, ASCII order |
| slash | 5 | repeated and trailing slashes collapsed, bare host gains `/` |
| percent | 8 | unreserved decoded (`%7E`, `%41`), reserved kept and upper-cased (`%2F`), space as `%20` |
| unicode | 5 | non-ASCII path/query percent-encoded, raw and encoded forms converge |
| query | 2 | empty values kept and sorted |

Six representative rows (full table in `docs/case-table.md`):

```text
HTTPS://News.Example.COM/Path/To?Q=1        -> https://news.example.com/Path/To?Q=1
https://news.example.com:443/x              -> https://news.example.com/x
https://news.example.com/a#frag?x=1         -> https://news.example.com/a
https://news.example.com/a?b=2&a=1          -> https://news.example.com/a?a=1&b=2
https://news.example.com//a///b/            -> https://news.example.com/a/b
https://news.example.com/%7Euser/a          -> https://news.example.com/~user/a
```

## Usage example

`examples/usage.py` is run by `tests/test_example_script.py`, so the output
below is verified on every test run:

```python
"""Runnable example: canonicalise URLs and de-duplicate two pages."""

from intel_dedup import IntelStore, body_sha256, canonicalize_url

URLS = [
    "HTTPS://News.Example.COM/Story/9?utm_source=wx&b=2&a=1#top",
    "https://news.example.com:443/Story/9?a=1&b=2",
    "https://other.example.net/Story/9",
]
for url in URLS:
    print(canonicalize_url(url))

page_html = '<link rel="canonical" href="https://other.example.net/Story/9">'
print("ignored:", canonicalize_url(URLS[0], page_html, allowed_hosts=["news.example.com"]))

store = IntelStore()
first = store.ingest(
    org_id="org-demo",
    site_id="site-demo",
    url="https://news.example.com/story/9",
    body_text="会员空间平台，发布情报简报。",
)
second = store.ingest(
    org_id="org-demo",
    site_id="site-demo",
    url="https://mirror.example.org/story/9",
    body_text="会员空间平台发布情报简报",
)
print(
    "entries:",
    len(store),
    "merged:",
    not second.created,
    "sources:",
    len(store.get(first.page_id).sources),
)
print(
    "same body hash:",
    body_sha256("会员空间平台，发布情报简报。")
    == body_sha256("会员空间平台发布情报简报"),
)
```

```text
https://news.example.com/Story/9?a=1&b=2
https://news.example.com/Story/9?a=1&b=2
https://other.example.net/Story/9
ignored: https://news.example.com/Story/9?a=1&b=2
entries: 1 merged: True sources: 2
same body hash: True
```

## Why the suite cannot pass by accident

`tests/test_antipatterns.py` keeps plausible shortcuts and asserts each one
disagrees with the expected table:

| naive implementation | caught by |
| --- | --- |
| lower-case the whole URL | path-case cases c01, c03 |
| parse the URL but keep query order | order cases o01, o02 |
| strip only utm_* parameters | tracking cases t03, t04 |
| drop every port | port case p03 |
| replace `//` with `/` | slash case s01 |
| trust any canonical link | AC2 foreign-host test |
| de-duplicate on whitespace-collapsed text | AC3 punctuation pair yields 2 rows |
| strip ASCII punctuation only | AC3 CJK punctuation pair yields 2 rows |

Each naive URL function is also run over all 46 cases and asserted to fail at
least one, so a table that no shortcut can satisfy is not possible.

## Integration points

The ticket allows interface stubs, so this deliverable has no network or
database dependency:

- `body_text` is supplied by the caller (extractor out of scope). Page HTML is
  passed as `html` when a canonical link may exist.
- `IntelStore` is the in-memory stand-in for `intel_raw_pages`. The column
  mapping is listed in the `IntelStore.ingest` docstring: id, org_id, site_id,
  url, canonical_url, url_hash, body_sha256, body_text, created_at,
  created_by, updated_at, deleted_at.
- Production wiring replaces `IntelStore` with a SQLAlchemy repository that
  runs the same two lookups before INSERT:
  `SELECT id FROM intel_raw_pages WHERE org_id = :org AND site_id = :site AND url_hash = :url_hash AND deleted_at IS NULL`,
  then `... AND body_sha256 = :body_hash AND created_at >= now() - interval '90 days'`.
  A unique index on `(org_id, site_id, url_hash)` makes the first rule a
  database guarantee rather than a race.

## Known limitations

- The body fingerprint is case sensitive: two pages differing only in letter
  case are treated as different bodies.
- Text is compared as-is apart from whitespace and punctuation; no Unicode
  NFKC folding, no HTML tag stripping, no language detection.
- The 90-day window is measured on `created_at` only; a merged source updates
  `updated_at` but does not extend the body window.
- URL de-duplication has no window by default (`url_window_days=None`); pass
  a number to bound it.
- Parameters are sorted by name with a stable sort, so repeated names keep
  their arrival order instead of being reordered by value.
- IPv6 literal hosts are re-bracketed when present but are not part of the
  46-case table; user info is dropped from the canonical form.
