"""The request and the progress events."""

from typing import Literal

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    request: str = Field(min_length=3, max_length=1000)


class ApprovalAnswer(BaseModel):
    allow: bool


class Event(BaseModel):
    """One line of progress, sent to the page as soon as it happens."""

    type: Literal["context", "model", "approval", "tool", "rejected", "answer", "failed"]
    title: str
    text: str
    at: float = Field(default=0, description="Seconds since the agent started")
    approval_id: str | None = None
    changes: list[str] = []


class WorkspaceFile(BaseModel):
    path: str
    text: str
