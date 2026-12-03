from __future__ import annotations
import json
from ai.client import AIClient


def filter_headlines(client: AIClient, headlines: list[str], max_items: int = 5) -> list[str]:
    """Return the most newsworthy headlines. Falls back to plain truncation."""
    if not client.enabled or not headlines:
        return headlines[:max_items]

    numbered = "\n".join(f"{i+1}. {h}" for i, h in enumerate(headlines))
    prompt = (
        f"You are filtering headlines for a printed morning newspaper digest.\n"
        f"From the list below, pick the {max_items} most newsworthy and distinct stories. "
        f"Avoid duplicates, fluff, and celebrity gossip. "
        f"Reply with ONLY a JSON array of the original headline strings, no explanation.\n\n"
        f"{numbered}"
    )
    result = client.complete(prompt, max_tokens=512)
    if not result:
        return headlines[:max_items]
    try:
        filtered = json.loads(result)
        if isinstance(filtered, list):
            return [str(h) for h in filtered[:max_items]]
    except (json.JSONDecodeError, ValueError):
        pass
    return headlines[:max_items]
