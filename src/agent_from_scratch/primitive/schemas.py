"""The request, the two JSON shapes the model may reply with, and the progress events."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentRequest(BaseModel):
    request: str = Field(min_length=3, max_length=500)
    # Keeps the prompt inside a small local model's context window.
    text: str = Field(default="", max_length=8000)


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str
    arguments: dict[str, Any]


class FinalAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    final_answer: str = Field(min_length=1)


class Event(BaseModel):
    """One line of progress, sent to the page as soon as it happens."""

    type: Literal["model", "tool", "rejected", "answer", "failed"]
    title: str
    text: str
    at: float = Field(default=0, description="Seconds since the agent started")
    summaries: list[str] = []
    files: list[str] = []
