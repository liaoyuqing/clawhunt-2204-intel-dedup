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
