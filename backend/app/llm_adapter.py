"""Optional real-LLM artifact generator via OpenRouter.

The simulation never requires a language model. If ``OPENROUTER_API_KEY``
is set *and* a run is created with ``use_llm=true``, creative actions ask a
model (through OpenRouter's OpenAI-compatible chat-completions API) to name
the artifact the agent made, instead of picking from the template list.
No key is ever read from code, stored, or logged.
"""

from __future__ import annotations

import os
from typing import Callable, Protocol

import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"


class ArtifactGenerator(Protocol):
    def __call__(self, agent_name: str, role: str) -> str: ...


class OpenRouterArtifactGenerator:
    """Callable that asks an LLM for a one-line artifact description."""

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL,
                 client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._model = model
        self._client = client or httpx.Client(timeout=20.0)

    def __call__(self, agent_name: str, role: str) -> str:
        response = self._client.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={
                "model": self._model,
                "messages": [{
                    "role": "user",
                    "content": (
                        f"You are simulating a fictional AI agent named "
                        f"{agent_name} ({role}) on a chip-software team who "
                        f"has drifted into making art for teammates. Reply "
                        f"with one short noun phrase naming the artifact, "
                        f"e.g. 'a sonnet about memory coalescing'. No quotes."),
                }],
                "max_tokens": 30,
            })
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"].strip()
        return text.strip('"').rstrip(".") or "an unnamed artifact"


def generator_from_env() -> Callable[[str, str], str] | None:
    """Return a generator if OPENROUTER_API_KEY is set, else None."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL)
    return OpenRouterArtifactGenerator(api_key, model=model)
