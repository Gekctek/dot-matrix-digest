"""Builds the news page: gathers every source, has the AI editor pick and write, or
falls back to plain headlines when AI is off or fails.
"""
from __future__ import annotations
import html
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import feedparser
import requests

from ai import editor
from sources import ourmidland

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
STATE_FILE = "news_state.json"   # what was printed lately, and today's finished page
KEEP_DAYS = 7                    # how long printed stories count as already seen
REUSE_HOURS = 3                  # reprints within this time reuse the page (saves AI cost)
MAX_AGE_HOURS = 48
MAX_PER_SOURCE = 40
MAX_ARTICLE_WORDS = 1500
STORIES = 6                      # written in full; 5 or 6 fit, and the rest print as headlines
ALSO = 20

# Never wanted, and easy to spot from the address. The AI editor catches the rest.
_EXCLUDED = re.compile(r"/(sports?|entertainment|entertainment-arts|celebrity|puzzles|horoscopes?)/"
                       r"|/opinion/|/commentary/", re.I)
_EXCLUDED_TITLE = re.compile(r"^(commentary|opinion|column|watch live|watch|live updates?)\s*[:|]", re.I)


def _clean(markup: str) -> str:
    text = re.sub(r"<(script|style|figure|figcaption)\b.*?</\1>", " ", markup or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def _limit(text: str, words: int) -> str:
    return " ".join(text.split()[:words])


def _fetch_rss(source: dict, headers: dict) -> list[dict]:
    resp = requests.get(source["url"], headers=headers, timeout=15)
    resp.raise_for_status()
    oldest = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)
    items = []
    for entry in feedparser.parse(resp.content).entries:
        published = ""
        if entry.get("published_parsed"):
            when = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            if when < oldest:
                continue
            published = when.astimezone().strftime("%a %b %d %H:%M")
        body = _clean((entry.get("content") or [{}])[0].get("value", ""))
        items.append({
            "title": _clean(entry.get("title", "")),
            "url": entry.get("link", ""),
            "published": published,
            "blurb": _limit(_clean(entry.get("summary", "")) or body, 50),
            # Some feeds carry the whole article; short bodies are just a teaser.
            "text": body if len(body.split()) >= 150 else "",
        })
    return items


_FETCHERS = {"rss": _fetch_rss, "ourmidland": ourmidland.fetch}


def _gather(sources: list[dict]) -> tuple[list[dict], list[str]]:
    """All usable stories from all sources, plus the names of sources that failed."""
    candidates, failed, seen = [], [], set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        fetches = [pool.submit(lambda s: _FETCHERS[s.get("type", "rss")](s, HEADERS), s) for s in sources]
    for source, fetch in zip(sources, fetches):   # in config order, so results don't depend on timing
        name = source["name"]
        try:
            items = fetch.result()
        except Exception as e:
            print(f"[news] {name} failed: {e}")
            failed.append(name)
            continue
        kept = 0
        for item in items:
            key = re.sub(r"\W+", "", item["title"].lower())
            if (not key or key in seen or kept >= MAX_PER_SOURCE
                    or _EXCLUDED.search(item["url"]) or _EXCLUDED_TITLE.match(item["title"])):
                continue
            seen.add(key)
            kept += 1
            candidates.append({**item, "id": len(candidates) + 1, "source": name, "scope": source["scope"].upper()})
        print(f"[news] {name}: {kept} stories")
    return candidates, failed


def _article_text(story: dict) -> str:
    """Full text for a picked story, or '' if the page can't be read."""
    if story["text"]:
        return _limit(story["text"], MAX_ARTICLE_WORDS)
    try:
        resp = requests.get(story["url"], headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[news] could not read {story['url']}: {e}")
        return ""
    # Some sites don't name their encoding, and requests then guesses Latin-1.
    if "charset" not in resp.headers.get("Content-Type", "").lower():
        resp.encoding = resp.apparent_encoding
    page = re.search(r"<article\b.*</article>", resp.text, re.S | re.I)
    paragraphs = [_clean(p) for p in re.findall(r"<p\b[^>]*>.*?</p>", page.group(0) if page else resp.text, re.S | re.I)]
    return _limit(" ".join(p for p in paragraphs if len(p) > 40), MAX_ARTICLE_WORDS)


def _load_state() -> dict:
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_state(state: dict):
    temp = STATE_FILE + ".tmp"
    with open(temp, "w") as f:
        json.dump(state, f)
    os.replace(temp, STATE_FILE)


def _headlines_only(candidates: list[dict], note: str) -> dict:
    """No AI: newest-first headlines and blurbs, taking turns between areas, nearest first."""
    queues = {scope: [c for c in candidates if c["scope"] == scope] for scope in editor.SCOPES}
    stories = []
    while any(queues.values()):
        for scope in editor.SCOPES:
            if queues[scope]:
                stories.append(queues[scope].pop(0))
    return {"stories": [{"scope": s["scope"], "headline": s["title"], "body": s["blurb"],
                         "source": s["source"], "url": s["url"]} for s in stories[:30]],
            "also": [], "note": note}


def build(config: dict, ai) -> dict:
    """The news page: {"stories": [...], "also": [...], "note": str}.

    Stories have scope, headline, body, source and url, best first. There may be more than
    fit, so the layout decides how many print; call remember() with those.
    """
    interests = config.get("interests", "").strip()
    weights = config.get("weights") or {}
    state = _load_state()
    today = datetime.now().strftime("%Y-%m-%d")

    if ai.enabled:
        page = state.get("page") or {}
        if (page.get("settings") == config and page.get("model") == ai.model
                and 0 <= time.time() - page.get("built", 0) < REUSE_HOURS * 3600):
            print("[news] reusing the page built earlier")
            return page["content"]

    candidates, failed = _gather(config.get("sources", []))
    if not candidates:
        raise RuntimeError(f"No news could be fetched (failed: {', '.join(failed) or 'none'})")
    note = f"Not available today: {', '.join(failed)}." if failed else ""

    if not ai.enabled:
        return _headlines_only(candidates, note)

    # Only earlier days count, so printing again today doesn't drop this morning's stories.
    earlier = [p for p in state.get("printed", []) if p["date"] < today]
    try:
        ranked = editor.pick(ai, candidates, interests, weights,
                             [{"date": p["date"], "headline": p["headline"]} for p in earlier])
        stories, also = ranked[:STORIES], ranked[STORIES:STORIES + ALSO]
        for story in stories:
            story["text"] = _article_text(story)
        stories = editor.write(ai, stories, interests)
        if not stories:
            raise RuntimeError("the AI editor returned no stories")
    except Exception as e:
        print(f"[news] AI editor failed: {e}")
        return _headlines_only(candidates, f"{note} AI editor unavailable, so these are unfiltered "
                                           f"headlines ({type(e).__name__}).".strip())

    also = [{**s, "headline": s["title"]} for s in also]
    editor.shorten(ai, stories + also)   # unprinted stories join the one-line headlines

    content = {
        "stories": [{k: s[k] for k in ("scope", "headline", "body", "source", "url")} for s in stories],
        "also": [{"scope": s["scope"], "headline": s["headline"], "url": s["url"]} for s in also],
        "note": note,
    }
    state["page"] = {"built": time.time(), "settings": config, "model": ai.model, "content": content}
    _save_state(state)
    return content


def remember(stories: list[dict]):
    """Record what was printed in full, so later days don't repeat it."""
    today = datetime.now()
    cutoff = (today - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    state = _load_state()
    printed = [p for p in state.get("printed", []) if p["date"] >= cutoff]
    known = {(p["date"], p["url"]) for p in printed}
    date = today.strftime("%Y-%m-%d")
    printed += [{"date": date, "headline": s["headline"], "url": s["url"]}
                for s in stories if (date, s["url"]) not in known]
    state["printed"] = printed
    _save_state(state)
