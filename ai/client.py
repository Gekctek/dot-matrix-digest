from __future__ import annotations
import json
from typing import Optional

DEFAULT_MODEL = "claude-sonnet-5-5"


class AIClient:
    """Thin wrapper around Anthropic Claude. Check `.enabled` first; it is False with no key."""

    def __init__(self, api_key: Optional[str], model: str = DEFAULT_MODEL):
        self._client = None
        self.model = model
        if api_key:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=api_key, timeout=300.0)
            except ImportError:
                print("[ai] anthropic package not installed — AI features disabled")

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def _ask(self, prompt: str, system: str | None, effort: str, schema: dict | None) -> str:
        output_config: dict = {"effort": effort}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        kwargs: dict = {"system": system} if system else {}
        # If the model declines a request (news covers grim topics), the API retries it on
        # a fallback model within the same call. Haiku has no fallback model.
        if "haiku" not in self.model:
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        msg = self._client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            output_config=output_config,
            messages=[{"role": "user", "content": prompt}],
            **kwargs,
        )
        print(f"[ai] {msg.model}: {msg.usage.input_tokens} tokens in, {msg.usage.output_tokens} out")
        if msg.stop_reason != "end_turn":
            raise RuntimeError(f"AI reply was not usable (stop reason: {msg.stop_reason})")
        return "".join(b.text for b in msg.content if b.type == "text")

    def complete(self, prompt: str) -> Optional[str]:
        """Short plain-text answer, or None if AI is off."""
        return self._ask(prompt, None, "low", None).strip() if self.enabled else None

    def structured(self, system: str, prompt: str, schema: dict, effort: str = "medium") -> dict:
        """Answer matching a JSON schema. Raises if AI is off or the request fails."""
        if not self.enabled:
            raise RuntimeError("AI is not configured")
        return json.loads(self._ask(prompt, system, effort, schema))


def from_config(config: dict) -> AIClient:
    ai_conf = config.get("ai", {})
    return AIClient(
        api_key=ai_conf.get("api_key") or None,
        model=ai_conf.get("model", DEFAULT_MODEL),
    )
