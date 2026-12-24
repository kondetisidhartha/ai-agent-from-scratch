"""Pause the agent until the user allows or refuses an action."""

import asyncio
from uuid import uuid4

from ..core.errors import NotFoundError

WAIT_SECONDS = 300


class Approvals:
    def __init__(self) -> None:
        self._waiting: dict[str, asyncio.Future[bool]] = {}

    def ask(self) -> str:
        approval_id = uuid4().hex
        self._waiting[approval_id] = asyncio.get_running_loop().create_future()
        return approval_id

    async def wait(self, approval_id: str) -> bool:
        """No answer counts as no."""
        try:
            async with asyncio.timeout(WAIT_SECONDS):
                return await self._waiting[approval_id]
        except TimeoutError:
            return False
        finally:
            del self._waiting[approval_id]

    def answer(self, approval_id: str, allow: bool) -> None:
        future = self._waiting.get(approval_id)
        if future is None or future.done():
            raise NotFoundError("The agent is no longer waiting for this answer.")
        future.set_result(allow)
