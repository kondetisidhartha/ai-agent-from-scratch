"""What a tool is, and the workspace that tools share during one run."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from ..core.errors import RejectedError
from ..core.llm import LLM


@dataclass
class Workspace:
    """Everything one run works with.

    The model only gets the names of the texts. Python holds the texts themselves, so the model
    cannot change them by copying them badly, and hidden instructions in them do not reach it.
    """

    request: str
    llm: LLM
    pdf_dir: Path
    texts: dict[str, str] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)  # File name and the text inside.

    @property
    def summaries(self) -> list[str]:
        return [text for name, text in self.texts.items() if name.startswith("summary_")]

    def get_text(self, name: str) -> str:
        if name in self.texts:
            return self.texts[name]
        if not self.texts:
            raise RejectedError("There is no text. Ask the user for one in a final answer.")
        raise RejectedError(f"There is no text named '{name}'. Use: {', '.join(self.texts)}.")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    when_to_use: str
    arguments: type[BaseModel]
    check: Callable[..., None]  # Refuses calls that make no sense right now.
    run: Callable[..., Awaitable[str]]
    only_if_asked_for: str = ""  # A word that the request must contain.
