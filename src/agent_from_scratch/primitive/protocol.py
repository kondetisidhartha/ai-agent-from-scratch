"""The agreement with the model: which JSON it may send, and how Python reads it.

Built-in tool calling does this for you. Here it is only text in a prompt, so the model can
break every rule, and Python has to check all of them.
"""

import json
import re

from pydantic import BaseModel, ValidationError

from ..core.errors import RejectedError
from ..tools import Tool, Workspace
from .schemas import FinalAnswer, ToolCall

INSTRUCTIONS = """\
You are an agent that helps with texts. You can only ask for tools, one at a time. The app runs the
tool and sends you the result.

Tools:
{tools}

Reply with exactly one JSON object and nothing else. There are two kinds:
{{"tool": "<tool name>", "arguments": {{"<argument>": "<value>"}}}}
{{"final_answer": "<your message to the user>"}}

Which tools to use:
{when_to_use}

Do only what the user asked for, with as few tools as possible, then give the final answer.
If you need a text and there is none, ask for it in the final answer.
"""


def build_instructions(tools: dict[str, Tool]) -> str:
    return INSTRUCTIONS.format(
        tools="\n".join(describe_tool(tool) for tool in tools.values()),
        when_to_use="\n".join(f"- {tool.when_to_use}" for tool in tools.values()),
    )


def describe_tool(tool: Tool) -> str:
    fields = tool.arguments.model_fields.items()
    arguments = "; ".join(f"{name}: {field.description}" for name, field in fields)
    return f"- {tool.name}. {tool.description} Arguments: {arguments}."


def describe_request(workspace: Workspace) -> str:
    texts = ", ".join(f"'{name}' ({len(t.split())} words)" for name, t in workspace.texts.items())
    return f"Request: {workspace.request}\nAvailable texts: {texts or 'none'}"


def describe_result(tool: Tool, result: str, workspace: Workspace) -> str:
    """Repeat the request after each result, because a small model loses track of it."""
    return (
        f'Result of {tool.name}: {result}\n\nThe user asked: "{workspace.request}"\n'
        "If nothing the user asked for is missing, reply with final_answer. "
        "If something is missing, use the next tool."
    )


def parse_reply(reply: str) -> ToolCall | FinalAnswer:
    """Read the model's reply, or explain to the model what is wrong with it."""
    # Models often wrap JSON in a Markdown code block, which is harmless.
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", reply.strip(), re.DOTALL)
    text = fenced.group(1) if fenced else reply.strip()
    try:
        data, end = json.JSONDecoder().raw_decode(text)
        if "{" in text[end:]:
            raise RejectedError("You sent more than one JSON object. Send only the first step.")
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RejectedError("The reply is not one valid JSON object.") from exc
    if not isinstance(data, dict) or ("tool" in data) == ("final_answer" in data):
        raise RejectedError('The JSON needs either "tool" or "final_answer".')
    return read(ToolCall if "tool" in data else FinalAnswer, data)


def find_tool(call: ToolCall, tools: dict[str, Tool]) -> tuple[Tool, BaseModel]:
    """Only tools from the list can run, and only with the arguments they expect."""
    if call.tool not in tools:
        raise RejectedError(f"There is no tool '{call.tool}'. Use: {', '.join(tools)}.")
    tool = tools[call.tool]
    return tool, read(tool.arguments, call.arguments)


def read[Model: BaseModel](model: type[Model], data: dict) -> Model:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise RejectedError(f"Wrong JSON fields. {problems}") from exc
