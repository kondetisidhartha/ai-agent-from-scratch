"""Tools the agent may use. Each one is a Python function with a description for the model."""

from .base import Tool, Workspace
from .pdf import create_pdf_tool
from .summarize import summarize_tool

TOOLS = {tool.name: tool for tool in (summarize_tool, create_pdf_tool)}


def choose_tools(request: str) -> dict[str, Tool]:
    """Offer only tools the request can need. The model cannot misuse a tool it does not have."""
    return {name: tool for name, tool in TOOLS.items() if tool.only_if_asked_for in request.lower()}


__all__ = ["TOOLS", "Tool", "Workspace", "choose_tools"]
