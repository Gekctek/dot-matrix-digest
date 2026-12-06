import textwrap
import feedparser


def fetch(feed_config: dict) -> list[str]:
    parsed = feedparser.parse(feed_config["url"])
    max_items = feed_config.get("max_items", 5)
    items = []
    for entry in parsed.entries[:max_items]:
        title = entry.get("title", "").strip()
        summary = entry.get("summary", "").strip()
        if summary:
            items.append(f"{title} -- {textwrap.shorten(summary, width=120, placeholder='...')}")
        else:
            items.append(title)
    return items
