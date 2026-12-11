from sources import feeds, ourmidland

_SCRAPERS = {"ourmidland": ourmidland.fetch}


def fetch(config: dict) -> dict[str, list[str]]:
    """Returns a dict of feed_name -> list of headlines.

    Entries are RSS feeds by default; `type: ourmidland` uses a page scraper.
    """
    results = {}
    for feed_config in config.get("rss_feeds", []):
        name = feed_config.get("name", feed_config.get("url", "News"))
        fetcher = _SCRAPERS.get(feed_config.get("type"), feeds.fetch)
        results[name] = fetcher(feed_config)
    return results
