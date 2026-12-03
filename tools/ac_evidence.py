"""Write docs/checks/ac-states.log from real function calls.

Every value in the log is produced by running the library, never typed by
hand, so the log and the pytest suite cannot disagree silently.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intel_dedup import IntelStore, canonicalize_url  # noqa: E402
from tests.test_antipatterns import (  # noqa: E402
    NAIVE_URL_IMPLEMENTATIONS,
    mismatches,
)
from tests.url_case_table import CATEGORIES, URL_CASES  # noqa: E402

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
BODY = "会员空间平台发布第一期情报简报，覆盖三十家会员企业。"
BODY_VARIANT = "会员空间平台发布第一期情报简报， 覆盖三十家会员企业！"
PAGE = "https://news.example.com/a?utm_source=wx&id=7"
LOCAL = "https://news.example.com/a?id=7"
FOREIGN_HTML = (
    '<html><head><link rel="canonical" href="https://other.example.net/story/9">'
    "</head></html>"
)

ROWS = []


def add(ac: str, item: str, expected: str, actual: str, evidence: str, ok: bool) -> None:
    ROWS.append((ac, item, str(expected), str(actual), evidence, ok))


def entry_count_for_pair(window_days: int) -> int:
    store = IntelStore()
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY, now=T0)
    store.ingest(
        org_id="o",
        site_id="s",
        url="https://news.example.com/b",
        body_text=BODY_VARIANT,
        now=T0 + timedelta(days=window_days),
    )
    return len(store)


def main() -> int:
    mismatched = [row[0] for row in URL_CASES if canonicalize_url(row[2]) != row[3]]
    add("AC1", "url_case_count", ">= 30", len(URL_CASES), "tests/url_case_table.py", len(URL_CASES) >= 30)
    add(
        "AC1",
        "url_cases_matching_expected",
        str(len(URL_CASES)) + "/" + str(len(URL_CASES)),
        str(len(URL_CASES) - len(mismatched)) + "/" + str(len(URL_CASES)),
        "docs/case-table.md",
        not mismatched,
    )
    covered = sorted({row[1] for row in URL_CASES})
    add(
        "AC1",
        "category_coverage",
        "/".join(CATEGORIES),
        "/".join(covered),
        "tests/test_url_canonical_cases.py::test_table_covers_every_required_category",
        covered == sorted(CATEGORIES),
    )
    caught = [fn.__name__ for fn in NAIVE_URL_IMPLEMENTATIONS if mismatches(fn)]
    add(
        "AC1",
        "naive_implementations_rejected",
        str(len(NAIVE_URL_IMPLEMENTATIONS)) + "/" + str(len(NAIVE_URL_IMPLEMENTATIONS)),
        str(len(caught)) + "/" + str(len(NAIVE_URL_IMPLEMENTATIONS)),
        "tests/test_antipatterns.py::test_naive_url_implementation_fails_at_least_one_case",
        len(caught) == len(NAIVE_URL_IMPLEMENTATIONS),
    )

    foreign = canonicalize_url(PAGE, FOREIGN_HTML, allowed_hosts=["news.example.com"])
    add("AC2", "foreign_canonical_ignored", LOCAL, foreign,
        "tests/test_rel_canonical.py::test_foreign_canonical_is_ignored_with_explicit_whitelist",
        foreign == LOCAL)
    default_foreign = canonicalize_url(PAGE, FOREIGN_HTML)
    add("AC2", "foreign_canonical_ignored_default_rules", LOCAL, default_foreign,
        "tests/test_rel_canonical.py::test_foreign_canonical_is_ignored_with_default_whitelist",
        default_foreign == LOCAL)
    adopted = canonicalize_url(
        PAGE,
        '<html><head><link rel="canonical" href="https://mirror.example.org/story/9"></head></html>',
        allowed_hosts=["news.example.com", "mirror.example.org"],
    )
    add("AC2", "whitelisted_canonical_adopted", "https://mirror.example.org/story/9", adopted,
        "tests/test_rel_canonical.py::test_whitelisted_second_host_is_adopted",
        adopted == "https://mirror.example.org/story/9")

    add("AC3", "entries_for_whitespace_punctuation_pair", "1", entry_count_for_pair(0),
        "tests/test_dedup_store.py::test_whitespace_and_punctuation_variants_create_one_entry",
        entry_count_for_pair(0) == 1)
    store = IntelStore()
    first = store.ingest(org_id="o", site_id="s", url="https://news.example.com/a", body_text=BODY, now=T0)
    store.ingest(org_id="o", site_id="s", url="https://news.example.com/b", body_text=BODY_VARIANT, now=T0)
    kinds = ",".join(ref.kind for ref in store.get(first.page_id).sources)
    add("AC3", "recorded_source_kinds", "original,same_body", kinds,
        "tests/test_dedup_store.py::test_whitespace_and_punctuation_variants_create_one_entry",
        kinds == "original,same_body")
    add("AC3", "entries_at_day_89", "1", entry_count_for_pair(89),
        "tests/test_dedup_store.py::test_body_window_keeps_matches_inside_ninety_days",
        entry_count_for_pair(89) == 1)
    add("AC3", "entries_at_day_91", "2", entry_count_for_pair(91),
        "tests/test_dedup_store.py::test_body_window_expires_after_ninety_days",
        entry_count_for_pair(91) == 2)

    pytest_log = ROOT / "docs" / "checks" / "pytest.log"
    last = ""
    if pytest_log.exists():
        raw = pytest_log.read_bytes()
        if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
            text = raw.decode("utf-16")
        else:
            text = raw.decode("utf-8-sig", errors="replace")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
    if last:
        add("ALL", "pytest_last_line", "all tests pass", last, "docs/checks/pytest.log", "passed" in last and "failed" not in last)

    width = max(len(row[1]) for row in ROWS) + 2
    lines = ["AC | item | expected | actual | evidence"]
    for ac, item, expected, actual, evidence, _ok in ROWS:
        lines.append("{0} | {1} | {2} | {3} | {4}".format(ac, item.ljust(width), expected, actual, evidence))
    target = ROOT / "docs" / "checks" / "ac-states.log"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    bad = [row[1] for row in ROWS if not row[5]]
    print("rows={0} mismatched={1}".format(len(ROWS), bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
