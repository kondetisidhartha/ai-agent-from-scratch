"""Checks on the final answer. A model can say that it did something without doing it."""

import re

from ..core.errors import RejectedError
from ..tools import Workspace

DONE = r"(?:created|saved|made|generated|ready|attached|available|done|converted)"
CLAIMS_PDF = re.compile(rf"\b{DONE}\b.*\bpdf\b|\bpdf\b.*\b{DONE}\b", re.IGNORECASE)
DENIES = re.compile(r"\b(?:no|not|cannot|without|if|once|need|please)\b|n't\b", re.IGNORECASE)


def check_answer(answer: str, workspace: Workspace) -> None:
    for name in re.findall(r"[\w-]+\.pdf\b", answer):
        if name not in workspace.files:
            made = ", ".join(workspace.files) or "none"
            raise RejectedError(f"There is no file '{name}'. PDFs you created: {made}.")
    if workspace.files:
        return
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        if CLAIMS_PDF.search(sentence) and not DENIES.search(sentence):
            raise RejectedError("No PDF was created. Use create_pdf, or do not claim it.")
