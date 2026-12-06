import textwrap
import time
import threading
import feedparser
from datetime import datetime, timezone


class AlertWatcher:
    def __init__(self, config: dict, on_alert):
        self.config = config
        self.on_alert = on_alert  # callback(message: str)
        self.interval = config.get("check_interval_seconds", 300)
        self.keywords = [k.lower() for k in config.get("keywords", [])]
        self.feeds = config.get("feeds", [])
        self._seen = set()
        self._stop = threading.Event()

    def _check(self):
        for feed_conf in self.feeds:
            parsed = feedparser.parse(feed_conf["url"])
            for entry in parsed.entries:
                uid = entry.get("id") or entry.get("link") or entry.get("title")
                if not uid or uid in self._seen:
                    continue
                self._seen.add(uid)
                title = entry.get("title", "")
                summary = entry.get("summary", "")
                text = f"{title} {summary}".lower()
                if any(kw in text for kw in self.keywords):
                    self.on_alert(f"{title}\n{textwrap.shorten(summary, width=200, placeholder='...')}")

    def _loop(self):
        while not self._stop.wait(self.interval):
            try:
                self._check()
            except Exception as e:
                print(f"[alert watcher] error: {e}")

    def start(self):
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    def stop(self):
        self._stop.set()
