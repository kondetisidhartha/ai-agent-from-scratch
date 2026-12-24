"""The two tools, without a model where possible."""

import re
from io import BytesIO

import pytest
from pypdf import PdfReader

from agent_from_scratch.core.errors import RejectedError
from agent_from_scratch.tools import TOOLS, Workspace, choose_tools
from agent_from_scratch.tools.pdf import FILE_NAME, CreatePdfArguments, create_pdf, make_file_name
from agent_from_scratch.tools.summarize import SummarizeArguments, summarize_text


class FakeLLM:
    def __init__(self, answer):
        self.answer, self.messages = answer, None

    async def ask(self, instructions, messages):
        self.messages = messages
        return self.answer


def workspace(tmp_path, text="Bees dance.", llm=None):
    return Workspace("x", llm, tmp_path, {"source": text})


@pytest.mark.parametrize("request_text", ["Summarize this", "Make a document"])
def test_the_pdf_tool_is_only_offered_when_asked_for(request_text):
    assert list(choose_tools(request_text)) == ["summarize_text"]
    assert list(choose_tools(request_text + " as a Pdf")) == ["summarize_text", "create_pdf"]


async def test_creates_a_readable_pdf_with_several_pages(tmp_path):
    space = workspace(tmp_path, "Grüße “aus” Berlin – 日本\n" + "A long line of text. " * 900)
    await create_pdf(CreatePdfArguments(title="Müller’s report", text_name="source"), space)
    [name] = space.files
    reader = PdfReader(BytesIO((tmp_path / name).read_bytes()))
    first_page = reader.pages[0].extract_text()
    assert len(reader.pages) > 1
    assert "Müller's report" in first_page
    assert 'Grüße "aus" Berlin - ??' in first_page


@pytest.mark.parametrize(
    "title", ["../../etc/passwd", "/tmp/x", "日本", "a" * 100, "..", "A B.pdf"]
)
def test_file_names_are_always_safe(title):
    assert FILE_NAME.fullmatch(make_file_name(title))


def test_refuses_to_create_the_same_pdf_twice(tmp_path):
    space = workspace(tmp_path)
    space.files["a.pdf"] = "source"
    with pytest.raises(RejectedError, match="already contains"):
        TOOLS["create_pdf"].check(CreatePdfArguments(title="Other", text_name="source"), space)


async def test_summary_is_saved_under_a_name(tmp_path):
    llm = FakeLLM(" Bees dance to talk. ")
    space = workspace(tmp_path, llm=llm)
    result = await summarize_text(SummarizeArguments(text_name="source"), space)
    assert space.texts["summary_1"] == "Bees dance to talk."
    assert "summary_1" in result
    assert len(llm.messages) == 1  # It does not see the agent's history.
    with pytest.raises(RejectedError, match="already a summary"):
        TOOLS["summarize_text"].check(SummarizeArguments(text_name="summary_1"), space)


async def test_an_empty_summary_is_rejected(tmp_path):
    with pytest.raises(RejectedError, match="empty"):
        await summarize_text(
            SummarizeArguments(text_name="source"), workspace(tmp_path, llm=FakeLLM(" "))
        )


def test_an_unknown_text_lists_the_real_names(tmp_path):
    with pytest.raises(RejectedError, match=re.escape("Use: source.")):
        workspace(tmp_path).get_text("poem")
    with pytest.raises(RejectedError, match="There is no text"):
        Workspace("x", None, tmp_path).get_text("source")
