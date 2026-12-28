from __future__ import annotations
from ai.client import AIClient


def summarize_alert(client: AIClient, raw: str) -> str:
    """Condense a breaking news alert to fit cleanly on the page; as-is if AI is unavailable."""
    if not client.enabled:
        return raw
    try:
        return client.complete(
            f"Condense this breaking news alert to 1-2 sentences, plain text, no markdown:\n\n{raw}"
        ) or raw
    except Exception as e:
        print(f"[ai] alert not condensed: {e}")
        return raw
