"""Render docs/case-table.md from the shared case table and real calls."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intel_dedup import canonicalize_url  # noqa: E402
from tests.url_case_table import URL_CASES  # noqa: E402

HEADER = (
    "| case | category | input | expected canonical | actual | status |",
    "| --- | --- | --- | --- | --- | --- |",
)


def main() -> int:
    rows = list(HEADER)
    failures = 0
    for case_id, category, url, expected in URL_CASES:
        actual = canonicalize_url(url)
        ok = actual == expected
        failures += 0 if ok else 1
        rows.append(
            "| {0} | {1} | {2} | {3} | {4} | {5} |".format(
                case_id, category, url, expected, actual, "PASS" if ok else "FAIL"
            )
        )
    target = ROOT / "docs" / "case-table.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("cases={0} failures={1} table={2}".format(len(URL_CASES), failures, target.name))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
