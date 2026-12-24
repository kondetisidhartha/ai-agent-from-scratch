"""The agent loop: ask the model, run the tool it chose, send back the result, repeat."""

from collections.abc import AsyncIterator

from ..core.errors import AgentStoppedError, RejectedError
from ..tools import Tool, Workspace
from .checks import check_answer
from .protocol import (
    build_instructions,
    describe_request,
    describe_result,
    find_tool,
    parse_reply,
)
from .schemas import Event, FinalAnswer

MAX_TOOL_CALLS = 6
MAX_MISTAKES = 4


async def run_agent(workspace: Workspace, tools: dict[str, Tool]) -> AsyncIterator[Event]:
    instructions = build_instructions(tools)
    # The model remembers nothing, so the whole history is sent every time.
    history = [{"role": "user", "content": describe_request(workspace)}]
    done: list[str] = []
    mistakes = 0

    while True:
        # 1. The model decides what happens next.
        reply = await workspace.llm.ask(instructions, history)
        history.append({"role": "assistant", "content": reply})
        yield Event(type="model", title="The model replied", text=reply)

        try:
            # 2. Python reads and checks the decision.
            action = parse_reply(reply)
            if isinstance(action, FinalAnswer):
                check_answer(action.final_answer, workspace)
                yield Event(
                    type="answer",
                    title="Answer",
                    text=action.final_answer,
                    summaries=workspace.summaries,
                    files=list(workspace.files),
                )
                return
            tool, arguments = find_tool(action, tools)
            call = f"{tool.name} {arguments.model_dump_json()}"
            if call in done:
                raise RejectedError("You already did exactly this. Continue with the next step.")
            if len(done) == MAX_TOOL_CALLS:
                raise AgentStoppedError(f"Stopped after {MAX_TOOL_CALLS} tool calls.")

            # 3. Python runs the tool.
            tool.check(arguments, workspace)
            result = await tool.run(arguments, workspace)
        except RejectedError as problem:
            mistakes += 1
            yield Event(type="rejected", title="Python rejected this", text=str(problem))
            if mistakes == MAX_MISTAKES:
                raise AgentStoppedError(
                    f"The model made {MAX_MISTAKES} mistakes, so the agent stopped."
                ) from problem
            feedback = f"Rejected: {problem} Reply with one JSON object."
            history.append({"role": "user", "content": feedback})
            continue

        # 4. The result goes back to the model, and the loop starts again.
        done.append(call)
        yield Event(type="tool", title=f"Python ran {tool.name}", text=result)
        history.append({"role": "user", "content": describe_result(tool, result, workspace)})
