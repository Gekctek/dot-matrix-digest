"""Headlines scraped from the Midland Daily News (ourmidland.com) homepage.

The site's RSS feeds are blocked, so this reads the front page instead. Each
story appears as several links to the same /article/ URL: the first link text
is the headline, and a later, longer one is the summary.
"""
import html
import re
import textwrap

import requests

URL = "https://www.ourmidland.com/"
_LINK = re.compile(r'<a[^>]*href="([^"]*/article/[^"]*\.php)"[^>]*>(.*?)</a>', re.S)


def fetch(feed_config: dict) -> list[str]:
    resp = requests.get(
        feed_config.get("url", URL),
        headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"},
        timeout=15,
    )
    resp.raise_for_status()
    max_items = feed_config.get("max_items", 5)

    stories: dict[str, list[str]] = {}
    for href, text in _LINK.findall(resp.text):
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        if len(text) < 20:
            continue
        stories.setdefault(href, [])
        if text not in stories[href]:
            stories[href].append(text)

    items = []
    for texts in stories.values():
        if len(items) >= max_items:
            break
        title = texts[0]
        if title.startswith("OPINION:"):
            continue
        summaries = [t for t in texts[1:] if len(t) > len(title)]
        if summaries:
            summary = max(summaries, key=len).removesuffix("...").rstrip()
            items.append(f"{title} -- {textwrap.shorten(summary, width=120, placeholder='...')}")
        else:
            items.append(title)
    return items
