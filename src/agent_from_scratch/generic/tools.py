"""The tools. Pydantic checks the arguments and also creates the schema for the model."""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from ..core.errors import RejectedError
from .command import run_shell
from .files import read_text, resolve_writable_path
from .skills import find_skills


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadFile(Arguments):
    """Read a text file."""

    path: str = Field(description="File to read, for example notes.txt")


class WriteFile(Arguments):
    """Create a new text file, or replace a whole file."""

    path: str = Field(description="File to write")
    content: str = Field(description="The complete new content")


class EditFile(Arguments):
    """Replace one piece of text in an existing file."""

    path: str = Field(description="File to change")
    old_text: str = Field(description="Exact text to replace. It must occur exactly once.")
    new_text: str = Field(description="Text to put in its place")


class StoreMemory(Arguments):
    """Remember a fact for later. Only when the user asks you to remember something."""

    title: str = Field(description="Short title")
    content: str = Field(description="The fact to remember")


class RunCommand(Arguments):
    """Run a shell command to count or calculate something. Use read_file to read files."""

    command: str = Field(description="Bash command")


class UseSkill(Arguments):
    """Load the instructions for a special task. Call this first if a skill fits the request."""

    name: str = Field(description="Name of the skill")


async def read_file(arguments: ReadFile, root: Path) -> str:
    return read_text(root, arguments.path) or "(empty file)"


async def write_file(arguments: WriteFile, root: Path) -> str:
    target = resolve_writable_path(root, arguments.path)
    if target.is_dir():
        raise RejectedError(f"'{arguments.path}' is a folder.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(fix_line_breaks(arguments.content), encoding="utf-8")
    return f"Wrote {arguments.path}."


async def edit_file(arguments: EditFile, root: Path) -> str:
    target = resolve_writable_path(root, arguments.path)
    text = read_text(root, arguments.path)
    if not arguments.old_text:
        raise RejectedError("old_text is empty. Use write_file to write a whole file.")
    matches = text.count(arguments.old_text)
    if matches != 1:
        raise RejectedError(
            f"old_text must occur exactly once, but it occurs {matches} times. "
            f"The file contains:\n{text}"
        )
    text = text.replace(arguments.old_text, arguments.new_text)
    target.write_text(text, encoding="utf-8")
    return f"Changed {arguments.path}. It now contains:\n{text}"


async def store_memory(arguments: StoreMemory, root: Path) -> str:
    if not arguments.title.strip() or not arguments.content.strip():
        raise RejectedError("A memory needs a title and content.")
    name = re.sub(r"[^a-z0-9]+", "-", arguments.title.lower()).strip("-")[:50] or "memory"
    target = resolve_writable_path(root, f"memory/{name}.md")
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        f"# {arguments.title.strip()}\n\n{fix_line_breaks(arguments.content).strip()}\n", "utf-8"
    )
    return f"Remembered in memory/{name}.md."


async def run_command(arguments: RunCommand, root: Path) -> str:
    return await run_shell(arguments.command, root)


async def use_skill(arguments: UseSkill, root: Path) -> str:
    skills = find_skills(root)
    if arguments.name not in skills:
        raise RejectedError(f"There is no skill '{arguments.name}'. Use: {', '.join(skills)}.")
    return (
        "Nothing is done yet. Your next reply must be a tool call for step 1.\n"
        + skills[arguments.name].instructions
    )


def fix_line_breaks(text: str) -> str:
    """Small models sometimes escape line breaks twice, which would put a real \\n in the file."""
    return text if "\n" in text else text.replace("\\n", "\n")


@dataclass(frozen=True)
class Tool:
    name: str
    arguments: type[Arguments]
    run: Callable[..., Awaitable[str]]
    needs_approval: bool = False

    def describe(self) -> dict:
        """The format that the LLM API expects."""
        schema = self.arguments.model_json_schema()
        description = schema.pop("description")
        function = {"name": self.name, "description": description, "parameters": schema}
        return {"type": "function", "function": {**function, "strict": True}}


TOOLS = {
    tool.name: tool
    for tool in (
        Tool("read_file", ReadFile, read_file),
        Tool("write_file", WriteFile, write_file),
        Tool("edit_file", EditFile, edit_file),
        Tool("store_memory", StoreMemory, store_memory),
        Tool("run_command", RunCommand, run_command, needs_approval=True),
    )
}


def build_tools(root: Path) -> tuple[dict[str, Tool], list[dict]]:
    """The tools, and their descriptions for the model. Skills are listed in their own tool."""
    skills = find_skills(root)
    tools = TOOLS | ({"use_skill": Tool("use_skill", UseSkill, use_skill)} if skills else {})
    descriptions = [tool.describe() for tool in tools.values()]
    if skills:
        function = descriptions[-1]["function"]
        function["parameters"]["properties"]["name"]["enum"] = list(skills)
        listed = " ".join(f"{skill.name}: {skill.description}" for skill in skills.values())
        function["description"] += f" Skills: {listed}"
    return tools, descriptions
