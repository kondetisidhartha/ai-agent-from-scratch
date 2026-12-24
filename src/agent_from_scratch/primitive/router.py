"""Endpoints behind the Primitive agent tab."""

import time
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, StreamingResponse

from ..core.config import SettingsDep
from ..core.errors import AppError, NotFoundError
from ..core.llm import LLMDep
from ..core.security import require_this_computer
from ..tools import Workspace, choose_tools
from ..tools.pdf import FILE_NAME
from .loop import run_agent
from .schemas import AgentRequest, Event

# The agent writes files, so only this computer's own page may use it.
router = APIRouter(
    prefix="/api", tags=["Primitive agent"], dependencies=[Depends(require_this_computer)]
)


@router.post("/primitive-agent")
async def start_agent(body: AgentRequest, settings: SettingsDep, llm: LLMDep) -> StreamingResponse:
    """Send one JSON object per line while the agent works."""
    texts = {"source": body.text.strip()} if body.text.strip() else {}
    workspace = Workspace(body.request, llm, settings.pdf_dir, texts)
    started = time.monotonic()

    async def lines() -> AsyncIterator[str]:
        try:
            async for event in run_agent(workspace, choose_tools(body.request)):
                yield to_line(event)
        except AppError as exc:
            # The response has already started, so the error is sent as the last line.
            # PDFs that were already made are kept.
            files = list(workspace.files)
            yield to_line(Event(type="failed", title="Stopped", text=str(exc), files=files))

    def to_line(event: Event) -> str:
        event.at = round(time.monotonic() - started, 1)
        return event.model_dump_json() + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@router.get("/files/{name}")
async def download_file(name: str, settings: SettingsDep) -> FileResponse:
    path = settings.pdf_dir / name
    if not FILE_NAME.fullmatch(name) or not path.is_file():
        raise NotFoundError("This PDF does not exist.")
    return FileResponse(path, media_type="application/pdf", filename=name)
