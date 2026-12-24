"""What the model knows before it starts: rules, file names and the names of memories.

Memories are only listed. The model opens one when it needs it, which keeps the prompt short.
"""

from pathlib import Path

from .files import list_files

INSTRUCTIONS = """\
You are a helpful agent that works with the files in one folder. Use a tool when the request needs
one. Only make the changes the user asked for. When the request is done, answer the user in one or
two sentences.
"""


def build_instructions(root: Path) -> str:
    files = [name for name in list_files(root) if not is_memory(name) and name != "AGENTS.md"]
    parts = [INSTRUCTIONS, "Files: " + (", ".join(files) or "none")]
    if memories := [name for name in list_files(root) if is_memory(name)]:
        lines = "\n".join(f"- {name}" for name in memories)
        parts.append(f"Memories from earlier. Read one if it can answer the question:\n{lines}")
    rules = root / "AGENTS.md"
    if rules.is_file():
        parts.append(f"Rules from the user:\n{rules.read_text(encoding='utf-8').strip()}")
    return "\n\n".join(parts)


def is_memory(name: str) -> bool:
    return name.startswith("memory/") and name.endswith(".md")
