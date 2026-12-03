"""The 46-row URL canonicalisation case table.

Each row is (case id, category, input URL, expected canonical URL).  The table
is shared by the pytest suite and by tools/render_case_table.py so the
documented expected output cannot drift from the assertions.
"""

from __future__ import annotations

from typing import List, Tuple

Case = Tuple[str, str, str, str]

URL_CASES: List[Case] = [
    # --- tracking parameters -------------------------------------------------
    ("t01", "tracking", "https://news.example.com/a?utm_source=wx&utm_medium=social&id=7", "https://news.example.com/a?id=7"),
    ("t02", "tracking", "https://news.example.com/a?id=7&utm_campaign=spring", "https://news.example.com/a?id=7"),
    ("t03", "tracking", "https://news.example.com/a?spm=a1z.2&b=2", "https://news.example.com/a?b=2"),
    ("t04", "tracking", "https://news.example.com/a?from=timeline&p=1", "https://news.example.com/a?p=1"),
    ("t05", "tracking", "https://news.example.com/a?share=1&timestamp=1700000000&p=1", "https://news.example.com/a?p=1"),
    ("t06", "tracking", "https://news.example.com/a?UTM_Source=x&p=1", "https://news.example.com/a?p=1"),
    ("t07", "tracking", "https://news.example.com/a?utm_source=x&spm=1.2", "https://news.example.com/a"),
    ("t08", "tracking", "https://news.example.com/a?fbclid=abc&gclid=d&p=2", "https://news.example.com/a?p=2"),
    # --- scheme / host case --------------------------------------------------
    ("c01", "case", "HTTPS://News.Example.COM/Path/To?Q=1", "https://news.example.com/Path/To?Q=1"),
    ("c02", "case", "HTTP://NEWS.EXAMPLE.COM/", "http://news.example.com/"),
    ("c03", "case", "https://news.example.com/A/b/C", "https://news.example.com/A/b/C"),
    ("c04", "case", "HtTpS://news.example.com/x", "https://news.example.com/x"),
    ("c05", "case", "https://news.example.com./x", "https://news.example.com/x"),
    # --- ports ---------------------------------------------------------------
    ("p01", "port", "https://news.example.com:443/x", "https://news.example.com/x"),
    ("p02", "port", "http://news.example.com:80/x", "http://news.example.com/x"),
    ("p03", "port", "https://news.example.com:8443/x", "https://news.example.com:8443/x"),
    ("p04", "port", "http://news.example.com:443/x", "http://news.example.com:443/x"),
    ("p05", "port", "https://news.example.com:80/x", "https://news.example.com:80/x"),
    # --- fragment ------------------------------------------------------------
    ("f01", "fragment", "https://news.example.com/a#section-2", "https://news.example.com/a"),
    ("f02", "fragment", "https://news.example.com/a?p=1#top", "https://news.example.com/a?p=1"),
    ("f03", "fragment", "https://news.example.com/a#", "https://news.example.com/a"),
    ("f04", "fragment", "https://news.example.com/a#frag?x=1", "https://news.example.com/a"),
    # --- parameter order -----------------------------------------------------
    ("o01", "order", "https://news.example.com/a?b=2&a=1", "https://news.example.com/a?a=1&b=2"),
    ("o02", "order", "https://news.example.com/a?z=26&m=13&a=1", "https://news.example.com/a?a=1&m=13&z=26"),
    ("o03", "order", "https://news.example.com/a?b=2&a=1&b=0", "https://news.example.com/a?a=1&b=2&b=0"),
    ("o04", "order", "https://news.example.com/a?B=1&a=1", "https://news.example.com/a?B=1&a=1"),
    # --- slashes and trailing slash -----------------------------------------
    ("s01", "slash", "https://news.example.com//a///b/", "https://news.example.com/a/b"),
    ("s02", "slash", "https://news.example.com/a/b/", "https://news.example.com/a/b"),
    ("s03", "slash", "https://news.example.com/", "https://news.example.com/"),
    ("s04", "slash", "https://news.example.com", "https://news.example.com/"),
    ("s05", "slash", "https://news.example.com//", "https://news.example.com/"),
    # --- percent encoding ----------------------------------------------------
    ("e01", "percent", "https://news.example.com/%7Euser/a", "https://news.example.com/~user/a"),
    ("e02", "percent", "https://news.example.com/a%2Fb", "https://news.example.com/a%2Fb"),
    ("e03", "percent", "https://news.example.com/a%2fb", "https://news.example.com/a%2Fb"),
    ("e04", "percent", "https://news.example.com/search?q=a%20b", "https://news.example.com/search?q=a%20b"),
    ("e05", "percent", "https://news.example.com/a%41b", "https://news.example.com/aAb"),
    ("e06", "percent", "https://news.example.com/%E4%B8%AD%E6%96%87", "https://news.example.com/%E4%B8%AD%E6%96%87"),
    ("e07", "percent", "https://news.example.com/s?q=%7Efoo", "https://news.example.com/s?q=~foo"),
    ("e08", "percent", "https://news.example.com/s?q=a+b", "https://news.example.com/s?q=a%20b"),
    # --- non-ASCII and empty query ------------------------------------------
    ("u01", "unicode", "https://news.example.com/中文", "https://news.example.com/%E4%B8%AD%E6%96%87"),
    ("u02", "unicode", "https://news.example.com/s?q=中文", "https://news.example.com/s?q=%E4%B8%AD%E6%96%87"),
    ("u03", "unicode", "https://news.example.com/a b", "https://news.example.com/a%20b"),
    ("u04", "unicode", "https://news.example.com/a?", "https://news.example.com/a"),
    ("u05", "unicode", "https://news.example.com/中文/详情", "https://news.example.com/%E4%B8%AD%E6%96%87/%E8%AF%A6%E6%83%85"),
    # --- empty parameter values ---------------------------------------------
    ("q01", "query", "https://news.example.com/a?a=&b=1", "https://news.example.com/a?a=&b=1"),
    ("q02", "query", "https://news.example.com/a?b=1&a=", "https://news.example.com/a?a=&b=1"),
]

CATEGORIES = (
    "tracking",
    "case",
    "port",
    "fragment",
    "order",
    "slash",
    "percent",
    "unicode",
    "query",
)


def case_ids() -> List[str]:
    return [row[0] for row in URL_CASES]
