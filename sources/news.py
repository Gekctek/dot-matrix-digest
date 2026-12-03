from sources import feeds


def fetch(config: dict) -> dict[str, list[str]]:
    """Returns a dict of feed_name -> list of headlines."""
    results = {}
    for feed_config in config.get("rss_feeds", []):
        name = feed_config.get("name", feed_config["url"])
        results[name] = feeds.fetch(feed_config)
    return results
