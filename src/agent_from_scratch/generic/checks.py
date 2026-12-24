"""Checks on the final answer, using what really happened on the disk."""

import re
from pathlib import Path

from ..core.errors import RejectedError
from .files import list_files, read_text
from .tools import TOOLS, Arguments, RunCommand, WriteFile

CLAIMS_CHANGE = re.compile(
    r"\b(?:I(?:'ve| have)?|has been|have been|was|were|is now)\s+(?:\w+ly\s+)?"
    r"(?:re\w+ed|created|changed|updated|edited|written|wrote|saved|turned|converted|added|deleted)\b",
    re.IGNORECASE,
)

NUMBER = re.compile(r"\d+(?:\.\d+)?")


def check_files_were_read(arguments: Arguments, root: Path, seen: set[Path]) -> None:
    """A model guesses what is in a file, so it must know a file before it changes or uses it.

    Only refusing made a small model give up. So the refusal already contains the file.
    edit_file does not need this, because its old text must match the file exactly.
    """
    if isinstance(arguments, WriteFile):
        used = [arguments.path] if (root / arguments.path).exists() else []
    elif isinstance(arguments, RunCommand):
        used = [name for name in list_files(root) if Path(name).name in arguments.command]
    else:
        return
    for name in used:
        path = (root / name).resolve()
        if path not in seen:
            text = read_text(root, name)
            seen.add(path)
            raise RejectedError(
                f"You had not read {name} yet. This is what it contains:\n{text}\n\n"
                "If the answer is written there, answer now. To count or calculate, call "
                "run_command again with a command that fits this file. Never calculate yourself."
            )


def check_answer(answer: str, changes: list[str], tools: list[str], history: list[dict]) -> None:
    if not answer.strip():
        raise RejectedError("The answer is empty. Answer the user.")
    # Small models sometimes write a tool call as text, and then nothing happens.
    # Also tools that were removed during the run, such as run_command after a refusal.
    names = "|".join([*TOOLS, "use_skill"]).replace("_", "[_-]")
    if re.search(rf'"(?:{names})"', answer):
        raise RejectedError(
            "This is a tool call written as text. Call the tool, or answer in words."
        )
    if not changes and CLAIMS_CHANGE.search(answer):
        raise RejectedError(
            "No file was changed. Use write_file or edit_file now, or do not claim a change."
        )
    if unknown := find_unknown_numbers(answer, history):
        advice = "Tell the user in words that you could not find it out, without any number."
        if "run_command" in tools:
            advice = f"Get it with run_command. Do not calculate yourself. If that fails: {advice}"
        raise RejectedError(f"The number {unknown[0]} is in no tool result. {advice}")


def find_unknown_numbers(answer: str, history: list[dict]) -> list[str]:
    """Numbers that the model never saw, so it guessed or calculated them."""
    # Not Python's own rejections: they repeat the guessed number, so it would look known.
    sources = [history[0], *(message for message in history if message["role"] == "tool")]
    seen = " ".join(message["content"] for message in sources)
    without_list_numbers = re.sub(r"(?m)^\s*\d+[.)]\s", "", answer)
    known = set(NUMBER.findall(seen)) | set(NUMBER.findall(seen.replace(",", "")))
    return [n for n in NUMBER.findall(without_list_numbers.replace(",", "")) if n not in known]
