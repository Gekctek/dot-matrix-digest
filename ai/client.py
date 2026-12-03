from __future__ import annotations
from typing import Optional


class AIClient:
    """Thin wrapper around Anthropic Claude. All methods are no-ops if no API key."""

    def __init__(self, api_key: Optional[str], model: str = "claude-haiku-4-5-20251001"):
        self._client = None
        self.model = model
        if api_key:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=api_key)
            except ImportError:
                print("[ai] anthropic package not installed — AI features disabled")

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def complete(self, prompt: str, max_tokens: int = 1024) -> Optional[str]:
        if not self.enabled:
            return None
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text


def from_config(config: dict) -> AIClient:
    ai_conf = config.get("ai", {})
    return AIClient(
        api_key=ai_conf.get("api_key") or None,
        model=ai_conf.get("model", "claude-haiku-4-5-20251001"),
    )
