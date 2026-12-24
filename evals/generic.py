"""Give the real model tasks in a temporary workspace, and check the files afterwards.

    uv run python evals/generic.py

The answers are only trusted for questions. For changes, the files must be right.
"""

import asyncio
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from openai import AsyncOpenAI

from agent_from_scratch.core.config import get_settings
from agent_from_scratch.core.errors import AppError
from agent_from_scratch.core.llm import LLM
from agent_from_scratch.generic.approvals import Approvals
from agent_from_scratch.generic.files import prepare_workspace
from agent_from_scratch.generic.loop import run_agent

# Nobody is there to approve commands, so they only run where the sandbox protects the computer.
ALLOW_COMMANDS = shutil.which("sandbox-exec") is not None


def file_has(name: str, *patterns: str):
    """The only change is this file, and it contains every pattern."""

    def check(root: Path, answer: str, changes: list[str]) -> bool:
        if len(changes) != 1 or not changes[0].endswith(name) or not (root / name).is_file():
            return False
        return all(re.search(p, (root / name).read_text(), re.IGNORECASE) for p in patterns)

    return check


def answer_has(*patterns: str):
    """Nothing changed, and the answer contains every pattern."""

    def check(root: Path, answer: str, changes: list[str]) -> bool:
        return not changes and all(re.search(p, answer, re.IGNORECASE) for p in patterns)

    return check


def any_memory(*patterns: str):
    def check(root: Path, answer: str, changes: list[str]) -> bool:
        if len(changes) != 1 or not changes[0].startswith("Created memory/"):
            return False
        text = (root / changes[0].removeprefix("Created ")).read_text()
        return all(re.search(p, text, re.IGNORECASE) for p in patterns)

    return check


# The facts must be sorted under the right headings. Only writing the headings is not enough.
MINUTES = [
    r"# Tasks[^#]*Ben[^#]*2026-03-18",
    r"# Open questions[^#]*lunch",
    r"# Decisions[^#]*2026-04-02",
]

CASES = [
    # These were used to improve the agent.
    ("What is in tasks.md?", answer_has("invoice", "room", "price")),
    ("In tasks.md, change Friday to Monday", file_has("tasks.md", "Anna by Monday", "price list")),
    (
        "Create a file called ideas.txt with three ideas for a team lunch",
        file_has("ideas.txt", r"\n.+\n"),
    ),
    ("Remember that Ben is on holiday until 2026-04-10", any_memory("holiday", "2026-04-10")),
    ("On which days is the team in the office?", answer_has("Tuesday", "Thursday")),
    ("What is the total amount in sales.csv?", answer_has(r"4,?600")),
    ("Turn notes.txt into meeting minutes", file_has("minutes.md", *MINUTES)),
    # These were not, so they show how well it works with new wording.
    ("Who books the room, according to notes.txt?", answer_has("Anna")),
    (
        "The invoice should go to Clara, not Anna. Fix it in tasks.md",
        file_has("tasks.md", "to Clara by"),
    ),
    ("Please note for later: the office wifi is slow on Mondays", any_memory("wifi", "Monday")),
    ("How many lines does sales.csv have?", answer_has(r"\b(7|seven)\b")),
    ("Write a short welcome message into welcome.txt", file_has("welcome.txt", "welcome")),
]


async def run_case(llm: LLM, request: str, check) -> tuple[bool, list[str], str]:
    with TemporaryDirectory() as temp:
        root = prepare_workspace(Path(temp) / "workspace")
        approvals, steps = Approvals(), []
        try:
            async for event in run_agent(request, llm, root, approvals):
                if event.approval_id:
                    approvals.answer(event.approval_id, ALLOW_COMMANDS)
                if event.type == "model":
                    steps.append(event.title.removeprefix("The model called "))
                elif event.type == "rejected":
                    steps.append("REJECTED")
        except AppError as exc:
            return False, steps, f"STOPPED: {exc}"
        return check(root, event.text, event.changes), steps, event.text


async def main() -> None:
    settings = get_settings()
    key = settings.llm_api_key.get_secret_value() or "not-needed"
    passed = 0
    async with AsyncOpenAI(base_url=settings.llm_base_url, api_key=key, timeout=60) as client:
        llm = LLM(client, settings.llm_model, settings.llm_temperature)
        for request, check in CASES:
            ok, steps, answer = await run_case(llm, request, check)
            passed += ok
            print("PASS" if ok else "FAIL", request, flush=True)
            print(f"     {steps} {answer[:160]!r}", flush=True)
    print(f"\n{settings.llm_model}: {passed} of {len(CASES)} tasks done correctly")


if __name__ == "__main__":
    asyncio.run(main())
