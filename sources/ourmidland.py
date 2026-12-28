"""Headlines scraped from the Midland Daily News (ourmidland.com) homepage.

The site's RSS feeds are blocked, so this reads the front page instead. Each
story appears as several links to the same /article/ URL: the first link text
is the headline, and a later, longer one is the summary.
"""
import html
import re
from urllib.parse import urljoin

import requests

URL = "https://www.ourmidland.com/"
_LINK = re.compile(r'<a[^>]*href="([^"]*/article/[^"]*\.php)"[^>]*>(.*?)</a>', re.S)


def fetch(source: dict, headers: dict) -> list[dict]:
    url = source.get("url", URL)
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()

    stories: dict[str, list[str]] = {}
    for href, text in _LINK.findall(resp.text):
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        texts = stories.setdefault(urljoin(url, href), [])
        if len(text) >= 20 and text not in texts:
            texts.append(text)

    return [
        {"title": texts[0], "url": href, "published": "", "text": "",
         "blurb": max((t for t in texts[1:] if len(t) > len(texts[0])), key=len, default="")}
        for href, texts in stories.items() if texts
    ]
