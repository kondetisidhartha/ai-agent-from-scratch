"""Measure how often the real model uses the right tools. Needs a running LLM.

    uv run python evals/primitive.py

The unit tests check the code with a fake model. This checks the model itself. The tools are
replaced by quick stand-ins, so only the decisions are measured.
"""

import asyncio
from dataclasses import replace
from pathlib import Path

from openai import AsyncOpenAI

from agent_from_scratch.core.config import get_settings
from agent_from_scratch.core.errors import AppError
from agent_from_scratch.core.llm import LLM
from agent_from_scratch.primitive.loop import run_agent
from agent_from_scratch.tools import Workspace, choose_tools

TEXT = (Path(__file__).parents[1] / "samples/remote-work.txt").read_text()
SUMMARY = (
    "Working from home went well, with some problems.\n- Replies got faster.\n- Sick days fell."
)
SUMMARIZE = "summarize_text source"
PDF_OF_TEXT = "create_pdf source"
PDF_OF_SUMMARY = "create_pdf summary_1"

CASES = [
    # These were used to improve the instructions.
    ("Summarize this text", [SUMMARIZE]),
    ("Give me the key points", [SUMMARIZE]),
    ("Make a PDF of this text", [PDF_OF_TEXT]),
    ("Save this as a PDF", [PDF_OF_TEXT]),
    ("Summarize this text and save the summary as a PDF", [SUMMARIZE, PDF_OF_SUMMARY]),
    ("Create a PDF with a short summary", [SUMMARIZE, PDF_OF_SUMMARY]),
    ("Shorten this and give it to me as a PDF", [SUMMARIZE, PDF_OF_SUMMARY]),
    # These were not, so they show how well it works with new wording.
    ("What is this text about?", [SUMMARIZE]),
    ("TL;DR please", [SUMMARIZE]),
    ("Can you turn my text into a PDF file?", [PDF_OF_TEXT]),
    ("I need this text as a PDF, please don't change it", [PDF_OF_TEXT]),
    ("Please write a summary and export it to PDF", [SUMMARIZE, PDF_OF_SUMMARY]),
    ("I want a one-page PDF with the main points", [SUMMARIZE, PDF_OF_SUMMARY]),
]


async def run_case(llm: LLM, request: str) -> tuple[list[str], int, str]:
    calls: list[str] = []

    async def fake_summarize(arguments, workspace):
        calls.append(f"summarize_text {arguments.text_name}")
        name = f"summary_{len(workspace.summaries) + 1}"
        workspace.texts[name] = SUMMARY
        return f"Saved the summary as the text '{name}':\n{SUMMARY}"

    async def fake_pdf(arguments, workspace):
        calls.append(f"create_pdf {arguments.text_name}")
        workspace.files["report.pdf"] = arguments.text_name
        return f"Created the PDF 'report.pdf' from the text '{arguments.text_name}'."

    fakes = {"summarize_text": fake_summarize, "create_pdf": fake_pdf}
    tools = {name: replace(tool, run=fakes[name]) for name, tool in choose_tools(request).items()}
    workspace = Workspace(request, llm, Path("unused"), {"source": TEXT})
    rejected, answer = 0, ""
    try:
        async for event in run_agent(workspace, tools):
            rejected += event.type == "rejected"
            answer = event.text
    except AppError as exc:
        answer = f"STOPPED: {exc}"
    return calls, rejected, answer


async def main() -> None:
    settings = get_settings()
    key = settings.llm_api_key.get_secret_value() or "not-needed"
    passed = 0
    async with AsyncOpenAI(base_url=settings.llm_base_url, api_key=key, timeout=60) as client:
        llm = LLM(client, settings.llm_model, settings.llm_temperature)
        for request, expected in CASES:
            calls, rejected, answer = await run_case(llm, request)
            passed += calls == expected
            print("PASS" if calls == expected else "FAIL", request, flush=True)
            print(f"     {calls}, {rejected} rejected. {answer[:110]!r}", flush=True)
    print(f"\n{settings.llm_model}: {passed} of {len(CASES)} requests used the right tools")


if __name__ == "__main__":
    asyncio.run(main())
