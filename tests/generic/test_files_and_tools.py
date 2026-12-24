"""The workspace limits, the tools and the sandbox. No model is involved."""

import json
import shutil
import time

import pytest

from agent_from_scratch.core.errors import RejectedError
from agent_from_scratch.generic import command
from agent_from_scratch.generic.checks import check_answer, check_files_were_read
from agent_from_scratch.generic.context import build_instructions
from agent_from_scratch.generic.files import (
    describe_changes,
    list_files,
    prepare_workspace,
    resolve_path,
    resolve_writable_path,
    take_snapshot,
)
from agent_from_scratch.generic.tools import TOOLS, build_tools

needs_sandbox = pytest.mark.skipif(not shutil.which("sandbox-exec"), reason="needs macOS")


@pytest.fixture
def root(tmp_path):
    (tmp_path / "secret.txt").write_text("secret")
    return prepare_workspace(tmp_path / "workspace")


async def call(root, name, **arguments):
    tool = TOOLS[name]
    return await tool.run(tool.arguments(**arguments), root)


def test_the_sample_is_copied_only_once(root):
    (root / "tasks.md").write_text("mine")
    assert (prepare_workspace(root) / "tasks.md").read_text() == "mine"


@pytest.mark.parametrize(
    "path", ["../secret.txt", "/etc/passwd", "memory/../../secret.txt", ".", "link"]
)
async def test_files_outside_the_workspace_are_out_of_reach(root, path):
    (root / "link").symlink_to(root.parent / "secret.txt")
    for tool, more in (
        ("read_file", {}),
        ("write_file", {"content": "x"}),
        ("edit_file", {"old_text": "secret", "new_text": "x"}),
    ):
        with pytest.raises(RejectedError, match="not a file in the workspace"):
            await call(root, tool, path=path, **more)
    assert (root.parent / "secret.txt").read_text() == "secret"
    assert "link" not in list_files(root)


@pytest.mark.parametrize(
    "path", ["AGENTS.md", "agents.md", "memory/../AGENTS.md", ".agents/skills/x"]
)
def test_the_agent_cannot_change_its_own_rules(root, path):
    with pytest.raises(RejectedError, match="Only the user"):
        resolve_writable_path(root, path)
    assert resolve_path(root, "AGENTS.md").is_file()  # Reading is fine.


async def test_edit_changes_exactly_one_place(root):
    await call(root, "edit_file", path="tasks.md", old_text="Friday", new_text="Monday")
    assert "Anna by Monday" in (root / "tasks.md").read_text()
    for old in ("nothing like this", "- ", ""):
        with pytest.raises(RejectedError, match="old_text"):
            await call(root, "edit_file", path="tasks.md", old_text=old, new_text="x")


async def test_reading_explains_problems(root):
    with pytest.raises(RejectedError, match="Files: AGENTS.md"):
        await call(root, "read_file", path="missing.txt")
    (root / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(RejectedError, match="not a text file"):
        await call(root, "read_file", path="photo.jpg")
    (root / "long.txt").write_text("x" * 7000)
    with pytest.raises(RejectedError, match="too long"):
        await call(root, "read_file", path="long.txt")


async def test_memory_is_saved_and_listed_next_time(root):
    await call(root, "store_memory", title="../Wifi: slow!", content="Slow on Mondays")
    assert "Slow on Mondays" in (root / "memory" / "wifi-slow.md").read_text()
    assert "memory/wifi-slow.md" in build_instructions(root)
    assert "Slow on Mondays" not in build_instructions(root)  # Only the name is listed.


async def test_double_escaped_line_breaks_are_repaired(root):
    await call(root, "write_file", path="new/list.txt", content="one\\ntwo")
    assert (root / "new/list.txt").read_text() == "one\ntwo"


async def test_skills_are_listed_and_loaded_on_demand(root):
    broken = root / ".agents/skills/broken"
    broken.mkdir()
    (broken / "SKILL.md").write_text("no header")
    tools, descriptions = build_tools(root)
    listed = descriptions[-1]["function"]
    assert listed["parameters"]["properties"]["name"]["enum"] == ["meeting-minutes"]
    assert "clean minutes" in listed["description"]
    assert "Open questions" not in json.dumps(descriptions)
    skill = tools["use_skill"]
    assert "Open questions" in await skill.run(skill.arguments(name="meeting-minutes"), root)


def test_changes_come_from_the_disk(root):
    before = take_snapshot(root)
    (root / "new.txt").write_text("x")
    (root / "tasks.md").write_text("x")
    (root / "notes.txt").unlink()
    changes = describe_changes(before, take_snapshot(root))
    assert changes == ["Created new.txt", "Changed tasks.md", "Deleted notes.txt"]


def test_a_file_must_be_known_before_it_is_used(root):
    run = TOOLS["run_command"].arguments(command="wc -l sales.csv")
    seen = set()
    with pytest.raises(RejectedError, match="month,product,amount"):
        check_files_were_read(run, root, seen)
    check_files_were_read(run, root, seen)  # The refusal already contained the file.
    replace = TOOLS["write_file"].arguments(path="tasks.md", content="x")
    with pytest.raises(RejectedError, match="had not read tasks.md"):
        check_files_were_read(replace, root, set())


HISTORY = [
    {"role": "user", "content": "How much is it in 2026?"},
    {"role": "tool", "content": "total 4,600.50"},
    {"role": "assistant", "content": "maybe 77"},
    {"role": "user", "content": "Not accepted: The number 77 is in no tool result."},
]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (" ", "empty"),
        ('{"name": "read-file", "parameters": {}}', "written as text"),
        ("I have updated the file.", "No file was changed"),
        ("It is 77.", "The number 77"),
    ],
)
def test_wrong_answers_are_rejected(answer, reason):
    with pytest.raises(RejectedError, match=reason):
        check_answer(answer, [], ["read_file"], HISTORY)


def test_the_advice_fits_the_tools_that_are_left():
    for tools, suggested in ((["run_command"], True), (["read_file"], False)):
        with pytest.raises(RejectedError) as caught:
            check_answer("It is 77.", [], tools, HISTORY)
        assert ("run_command" in str(caught.value)) is suggested
    with pytest.raises(RejectedError, match="written as text"):
        check_answer('{"name": "run_command"}', [], ["read_file"], HISTORY)


@pytest.mark.parametrize(
    "answer", ["1. It is 4600.50 in 2026.", "It is 4,600.50.", "I can read files."]
)
def test_good_answers_are_accepted(answer):
    check_answer(answer, [], ["read_file"], HISTORY)


async def test_a_command_returns_its_output(root):
    assert await call(root, "run_command", command="wc -l < tasks.md; exit 3") == "Exit code 3\n5"
    assert "cut off" in await call(root, "run_command", command="yes | head -5000")


async def test_a_command_cannot_see_the_api_key(root, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "very-secret")
    assert "very-secret" not in await call(root, "run_command", command="env")


async def test_a_slow_command_is_stopped(root, monkeypatch):
    monkeypatch.setattr(command, "TIMEOUT_SECONDS", 0.5)
    started = time.monotonic()
    assert "Stopped after" in await call(root, "run_command", command="sleep 20 & sleep 20")
    assert time.monotonic() - started < 5


@needs_sandbox
@pytest.mark.parametrize(
    "attack",
    [
        "echo x > ../secret.txt",
        "echo x > AGENTS.md",
        "echo x > .agents/skills/x",
        "rm -rf .agents",
        "echo x > ~/../escaped.txt",
        "/usr/bin/curl -s -m 2 http://127.0.0.1:9",
    ],
)
async def test_the_sandbox_blocks_commands(root, attack):
    result = await call(root, "run_command", command=attack)
    assert not result.startswith("Exit code 0")
    assert (root.parent / "secret.txt").read_text() == "secret"
    assert (root / "AGENTS.md").read_text().startswith("- Write dates")
    assert (root / ".agents/skills/meeting-minutes/SKILL.md").is_file()
    assert not (root.parent / "escaped.txt").exists()


@needs_sandbox
async def test_the_sandbox_hides_personal_files(root, tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / "key.txt").write_text("my key")
    monkeypatch.setattr(command.Path, "home", lambda: home)
    result = await call(root, "run_command", command=f"cat {home}/key.txt")
    assert "my key" not in result
    assert "not permitted" in result
