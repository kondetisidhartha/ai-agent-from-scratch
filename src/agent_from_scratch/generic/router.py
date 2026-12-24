"""Endpoints behind the Generic agent tab."""

import time
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from ..core.config import SettingsDep
from ..core.errors import AppError
from ..core.llm import LLMDep
from ..core.security import require_this_computer
from .approvals import Approvals
from .files import describe_changes, prepare_workspace, take_snapshot
from .loop import run_agent
from .schemas import AgentRequest, ApprovalAnswer, Event, WorkspaceFile

# The agent changes files and runs commands, so only this computer's own page may use it.
router = APIRouter(
    prefix="/api/generic-agent",
    tags=["Generic agent"],
    dependencies=[Depends(require_this_computer)],
)
approvals = Approvals()


@router.post("")
async def start_agent(body: AgentRequest, settings: SettingsDep, llm: LLMDep) -> StreamingResponse:
    """Send one JSON object per line while the agent works."""
    root = prepare_workspace(settings.workspace_dir)
    before = take_snapshot(root)
    started = time.monotonic()

    async def lines() -> AsyncIterator[str]:
        try:
            async for event in run_agent(body.request, llm, root, approvals):
                yield to_line(event)
        except AppError as exc:
            # The response has already started, so the error is sent as the last line.
            changes = describe_changes(before, take_snapshot(root))
            yield to_line(Event(type="failed", title="Stopped", text=str(exc), changes=changes))

    def to_line(event: Event) -> str:
        event.at = round(time.monotonic() - started, 1)
        return event.model_dump_json() + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@router.post("/approvals/{approval_id}", status_code=204)
async def answer_approval(approval_id: str, body: ApprovalAnswer) -> None:
    """The user's answer. The waiting agent continues as soon as it arrives."""
    approvals.answer(approval_id, body.allow)


@router.get("/files")
async def show_files(settings: SettingsDep) -> list[WorkspaceFile]:
    files = take_snapshot(prepare_workspace(settings.workspace_dir))
    return [
        WorkspaceFile(path=name, text=data[:20_000].decode(errors="replace"))
        for name, data in files.items()
    ]
