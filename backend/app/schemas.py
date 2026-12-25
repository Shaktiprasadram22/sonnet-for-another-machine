"""Request schemas for the API (responses are plain dicts from the engine)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CreateRunRequest(BaseModel):
    scenario: str = "encouraged"
    policy: str = "balanced"
    seed: int = 7
    rounds: int = Field(default=40, ge=1, le=500)
    team_size: int = Field(default=8, ge=1, le=12)
    use_llm: bool = False  # only honoured if OPENROUTER_API_KEY is set


class StepRequest(BaseModel):
    rounds: int = Field(default=1, ge=1, le=100)


class EvalRequest(BaseModel):
    scenarios: list[str] = ["focused", "encouraged", "open-ended"]
    policies: list[str] = ["strict", "balanced", "permissive", "none"]
    seeds: list[int] = [1, 2, 3, 4, 5]
    rounds: int = Field(default=40, ge=1, le=500)
    team_size: int = Field(default=8, ge=1, le=12)
