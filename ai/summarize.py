from __future__ import annotations
from ai.client import AIClient


def summarize_headlines(client: AIClient, headlines: list[str], max_chars: int = 400) -> str | None:
    """Return a brief plain-text summary of headlines. Returns None if AI unavailable."""
    if not client.enabled or not headlines:
        return None

    items = "\n".join(f"- {h}" for h in headlines)
    prompt = (
        f"Summarize the following news headlines into 2-3 plain sentences suitable for printing "
        f"on a dot matrix printer. No markdown, no bullet points, 80-column wrap, under {max_chars} chars.\n\n"
        f"{items}"
    )
    return client.complete(prompt, max_tokens=256)


def summarize_alert(client: AIClient, raw: str) -> str:
    """Condense a breaking news alert to fit cleanly on the page."""
    if not client.enabled:
        return raw

    prompt = (
        f"Condense this breaking news alert to 1-2 sentences, plain text, no markdown:\n\n{raw}"
    )
    return client.complete(prompt, max_tokens=128) or raw
