"""Tool 2: save a text as a PDF. No LLM is involved."""

import asyncio
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fpdf import FPDF
from pydantic import BaseModel, ConfigDict, Field

from ..core.errors import RejectedError
from .base import Tool, Workspace

FILE_NAME = re.compile(r"[a-z0-9-]{1,80}\.pdf")
# The built-in PDF fonts only have Western European characters.
REPLACEMENTS = str.maketrans(
    {"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "...", "•": "-"}
)


class CreatePdfArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=100, description="short title for the PDF")
    text_name: str = Field(description="name of the text to put in the PDF")


def check_pdf(arguments: CreatePdfArguments, workspace: Workspace) -> None:
    workspace.get_text(arguments.text_name)
    for file, text_name in workspace.files.items():
        if text_name == arguments.text_name:
            raise RejectedError(f"'{file}' already contains '{text_name}'. Do not create it again.")


async def create_pdf(arguments: CreatePdfArguments, workspace: Workspace) -> str:
    text = workspace.get_text(arguments.text_name)
    name = make_file_name(arguments.title)
    await asyncio.to_thread(write_pdf, workspace.pdf_dir / name, arguments.title, text)
    workspace.files[name] = arguments.text_name
    return f"Created the PDF '{name}' from the text '{arguments.text_name}'."


def make_file_name(title: str) -> str:
    """Python chooses the file name. The model's title can never point to another folder."""
    words = re.sub(r"[^a-z0-9]+", "-", to_pdf_text(title).lower()).strip("-")[:40].strip("-")
    return f"{words or 'document'}-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:4]}.pdf"


def write_pdf(path: Path, title: str, text: str) -> None:
    pdf = FPDF(format="A4")
    pdf.set_margin(20)
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_title(to_pdf_text(title))
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.multi_cell(0, 9, to_pdf_text(title), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(0, 6, to_pdf_text(text), align="L", new_x="LMARGIN", new_y="NEXT")
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(path))


def to_pdf_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text.translate(REPLACEMENTS))
    return text.encode("latin-1", errors="replace").decode("latin-1")


create_pdf_tool = Tool(
    name="create_pdf",
    description="Saves a text as a PDF file.",
    when_to_use=(
        "PDF of a text: create_pdf, then final_answer.\n"
        "- PDF of a summary or a shorter version: summarize_text, then create_pdf with the "
        "summary's name, then final_answer."
    ),
    arguments=CreatePdfArguments,
    check=check_pdf,
    run=create_pdf,
    # Creating a file is a side effect, so it needs a clear request.
    only_if_asked_for="pdf",
)
