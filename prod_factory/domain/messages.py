"""Pydantic models for AI gateway messages and responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Message(BaseModel):
    """A single message in a chat conversation."""

    role: Literal["system", "user", "assistant"]
    content: str


class ModelRequest(BaseModel):
    """Payload sent to Together AI ``POST /v1/chat/completions``."""

    model: str
    messages: list[Message]
    temperature: float = 0.2
    max_tokens: int = 8192
    stream: bool = False


class ModelResponse(BaseModel):
    """Validated response from Together AI ``POST /v1/chat/completions``.

    Field extraction:
        content       ← choices[0].message.content (stripped)
        input_tokens  ← usage.prompt_tokens
        output_tokens ← usage.completion_tokens
        finish_reason ← choices[0].finish_reason
        raw_response  ← full JSON dict for audit log
    """

    model: str
    content: str
    input_tokens: int
    output_tokens: int
    finish_reason: str  # "stop" | "length" | "tool_calls"
    raw_response: dict[str, object] = Field(default_factory=dict)


class ModelTierConfig(BaseModel):
    """Routing configuration for one task type.

    Used by :class:`~prod_factory.gateway.router.TaskModelRouter`.
    """

    primary: str             # Together AI model slug (tier 1)
    secondary: str           # fallback slug (tier 2)
    tertiary: str | None = None  # fallback slug (tier 3); None for 2-tier tasks
