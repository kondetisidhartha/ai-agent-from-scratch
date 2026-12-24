"""The agent loop with built-in tool calling."""

import json
from collections.abc import AsyncIterator
from pathlib import Path

from pydantic import ValidationError

from ..core.errors import AgentStoppedError, RejectedError
from ..core.llm import LLM
from .approvals import Approvals
from .checks import check_answer, check_files_were_read
from .context import build_instructions
from .files import describe_changes, take_snapshot
from .schemas import Event
from .tools import Arguments, Tool, build_tools

MAX_TOOL_CALLS = 12
MAX_WRONG_ANSWERS = 5


async def run_agent(
    request: str, llm: LLM, root: Path, approvals: Approvals
) -> AsyncIterator[Event]:
    before = take_snapshot(root)
    instructions = build_instructions(root)
    yield Event(type="context", title="Python prepared the instructions", text=instructions)
    history = [{"role": "user", "content": request}]
    tools, descriptions = build_tools(root)
    used = mistakes = 0
    skill_open = False
    seen: set[Path] = set()  # Files whose content the model knows.

    while True:
        # 1. The tools are sent as data next to the messages, not as text in the prompt.
        reply = await llm.ask_with_tools(instructions, history, descriptions)
        history.append(reply)

        # 2. No tool call means that the model says it is finished. Python compares the files.
        if not reply.get("tool_calls"):
            changes = describe_changes(before, take_snapshot(root))
            try:
                check_answer(reply["content"], changes, list(tools), history)
                if skill_open and not changes:
                    skill_open = False  # Only one reminder, because not every skill writes a file.
                    raise RejectedError(
                        "No file was written yet. If the instructions ask for one, call write_file "
                        "now. If not, repeat your answer."
                    )
            except RejectedError as problem:
                mistakes += 1
                yield Event(type="model", title="The model answered", text=reply["content"])
                yield Event(type="rejected", title="Python rejected this", text=str(problem))
                if mistakes == MAX_WRONG_ANSWERS:
                    raise AgentStoppedError(
                        "The model did not give a correct answer, so the agent stopped."
                    ) from problem
                history.append({"role": "user", "content": f"Not accepted: {problem}"})
                continue
            yield Event(type="answer", title="Answer", text=reply["content"], changes=changes)
            return

        for call in reply["tool_calls"]:
            name, arguments = call["function"]["name"], call["function"]["arguments"]
            yield Event(type="model", title=f"The model called {name}", text=arguments)
            if used == MAX_TOOL_CALLS:
                raise AgentStoppedError(f"Stopped after {MAX_TOOL_CALLS} tool calls.")
            used += 1
            try:
                tool, parsed = read_call(tools, name, arguments)
                check_files_were_read(parsed, root, seen)
                # 3. Risky tools wait for the user.
                if tool.needs_approval:
                    approval_id = approvals.ask()
                    yield Event(
                        type="approval",
                        title="Allow this command?",
                        text=parsed.command,
                        approval_id=approval_id,
                    )
                    if not await approvals.wait(approval_id):
                        # A no counts for the whole run, so the model cannot keep asking.
                        tools, descriptions = without_tool(name, tools, descriptions)
                        raise RejectedError("The user did not allow this command. Do not retry it.")
                result = await tool.run(parsed, root)
                if name == "use_skill":
                    # Offered only once. Otherwise a small model loads it again and again.
                    skill_open = True
                    tools, descriptions = without_tool(name, tools, descriptions)
                if path := getattr(parsed, "path", None):
                    seen.add((root / path).resolve())
                yield Event(type="tool", title=f"Python ran {name}", text=result)
            except RejectedError as problem:
                result = f"Error: {problem}"
                yield Event(type="rejected", title="Not done", text=str(problem))
            # 4. The ID tells the model which call this result belongs to.
            history.append({"role": "tool", "tool_call_id": call["id"], "content": result})


def without_tool(
    name: str, tools: dict[str, Tool], descriptions: list[dict]
) -> tuple[dict[str, Tool], list[dict]]:
    return (
        {key: tool for key, tool in tools.items() if key != name},
        [item for item in descriptions if item["function"]["name"] != name],
    )


def read_call(tools: dict[str, Tool], name: str, arguments: str) -> tuple[Tool, Arguments]:
    if name not in tools:
        raise RejectedError(f"There is no tool '{name}'. Use: {', '.join(tools)}.")
    fields = tools[name].arguments.model_fields
    try:
        data = json.loads(arguments)
        if isinstance(data, dict) and len(data) == len(fields) == 1:
            # With one argument there is no doubt what is meant, even if its name is wrong.
            data = dict(zip(fields, data.values(), strict=True))
        return tools[name], tools[name].arguments.model_validate(data)
    except json.JSONDecodeError as exc:
        raise RejectedError("The arguments are not valid JSON.") from exc
    except ValidationError as exc:
        # A small model repeats a wrong argument name until it sees a correct example.
        example = json.dumps({field: f"<{info.description}>" for field, info in fields.items()})
        raise RejectedError(f"Wrong arguments. Call {name} like this: {example}") from exc
