"""The loop, from the web request to the changed file. Only the LLM is faked."""

import json
import threading

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from agent_from_scratch import main
from agent_from_scratch.core.config import Settings, get_settings
from agent_from_scratch.core.errors import NotFoundError
from agent_from_scratch.core.llm import LLM, get_llm
from agent_from_scratch.generic import approvals as approvals_module
from agent_from_scratch.generic import router
from agent_from_scratch.generic.approvals import Approvals

LOCAL = "http://localhost:8001"
URL = "/api/generic-agent"


def call(tool, call_id="call_1", **arguments):
    function = {"name": tool, "arguments": json.dumps(arguments)}
    return {"id": call_id, "type": "function", "function": function}


def reply(*calls, text=None):
    message = {"role": "assistant", "content": text}
    if calls:
        message["tool_calls"] = list(calls)
    return httpx.Response(200, json={"choices": [{"index": 0, "message": message}]})


EDIT = call("edit_file", path="tasks.md", old_text="Friday", new_text="Monday")
DONE = reply(text="Done.")


class FakeModel:
    def __init__(self, *replies):
        self.replies, self.bodies = list(replies), []

    def __call__(self, request):
        self.bodies.append(json.loads(request.content))
        return self.replies.pop(0)


@pytest.fixture
def root(tmp_path):
    return tmp_path / "workspace"


@pytest.fixture
def run(monkeypatch, root):
    overrides = main.app.dependency_overrides
    settings = Settings(_env_file=None, workspace_dir=root)
    monkeypatch.setitem(overrides, get_settings, lambda: settings)

    def send(model, request="Do it"):
        sdk = AsyncOpenAI(
            base_url="http://llm.test/v1",
            api_key="test",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(model)),
        )
        monkeypatch.setitem(overrides, get_llm, lambda: LLM(sdk, "fake", 0))
        app = TestClient(main.app, base_url=LOCAL, client=("127.0.0.1", 5000))
        response = app.post(URL, json={"request": request})
        assert response.status_code == 200, response.text
        return [json.loads(line) for line in response.text.splitlines()]

    return send


def types(events):
    return [event["type"] for event in events]


def test_changes_a_file_and_reports_it_from_the_disk(run, root):
    events = run(FakeModel(reply(EDIT), DONE))
    assert types(events) == ["context", "model", "tool", "answer"]
    assert events[-1]["changes"] == ["Changed tasks.md"]
    assert "Anna by Monday" in (root / "tasks.md").read_text()


def test_every_result_is_sent_back_with_the_id_of_its_call(run):
    two = [call("read_file", "a", path="tasks.md"), call("read_file", "b", path="missing.txt")]
    model = FakeModel(reply(*two), DONE)
    run(model)
    assert model.bodies[0]["tools"][0]["function"]["strict"] is True
    history = model.bodies[1]["messages"]
    assert [m.get("tool_call_id") for m in history] == [None, None, None, "a", "b"]
    assert "Anna" in history[3]["content"]
    assert "Error: There is no file" in history[4]["content"]


@pytest.mark.parametrize(
    ("wrong", "reason"),
    [
        (call("send_email"), "no tool 'send_email'"),
        (call("write_file", file="x.txt", content="x"), 'like this: {"path"'),
        (call("read_file", path=["tasks.md"]), 'like this: {"path"'),
        ({**EDIT, "function": {"name": "edit_file", "arguments": "{"}}, "not valid JSON"),
    ],
)
def test_wrong_calls_are_explained_to_the_model(run, wrong, reason):
    model = FakeModel(reply(wrong), DONE)
    assert reason in run(model)[2]["text"]
    assert reason in model.bodies[1]["messages"][-1]["content"]


def test_a_single_argument_may_have_the_wrong_name(run):
    assert "Anna" in run(FakeModel(reply(call("read_file", fp="tasks.md")), DONE))[2]["text"]


@pytest.mark.parametrize("allowed", [True, False])
def test_a_command_only_runs_after_approval(run, root, monkeypatch, allowed):
    asked = []

    async def wait(self, approval_id):
        asked.append(approval_id)
        assert not (root / "made.txt").exists()
        return allowed

    monkeypatch.setattr(Approvals, "wait", wait)
    model = FakeModel(reply(call("run_command", command="echo hi > made.txt")), DONE)
    events = run(model)
    assert types(events)[2] == "approval"
    assert events[2]["text"] == "echo hi > made.txt"
    assert asked == [events[2]["approval_id"]]
    assert (root / "made.txt").exists() is allowed
    assert types(events)[3] == ("tool" if allowed else "rejected")
    # After a no, the model cannot ask again in this run.
    offered = [tool["function"]["name"] for tool in model.bodies[1]["tools"]]
    assert ("run_command" in offered) is allowed


async def test_approval_waits_for_the_answer_and_works_once(monkeypatch):
    approvals = Approvals()
    first, second, forgotten = approvals.ask(), approvals.ask(), approvals.ask()
    approvals.answer(first, True)
    approvals.answer(second, False)
    assert await approvals.wait(first) is True
    assert await approvals.wait(second) is False
    monkeypatch.setattr(approvals_module, "WAIT_SECONDS", 0.01)
    assert await approvals.wait(forgotten) is False
    for used in (first, "unknown"):
        with pytest.raises(NotFoundError):
            approvals.answer(used, True)


def test_a_skill_is_loaded_once_and_followed(run):
    skill = reply(call("use_skill", name="meeting-minutes"))
    model = FakeModel(skill, reply(text="All good."), reply(text="All good."))
    events = run(model)
    assert "No file was written" in events[-2]["text"]
    offered = [[t["function"]["name"] for t in body["tools"]] for body in model.bodies]
    assert "use_skill" in offered[0]
    assert "use_skill" not in offered[1]


def test_stops_at_the_limits(run, monkeypatch):
    read = reply(call("read_file", path="tasks.md"))
    events = run(FakeModel(*[read] * 13))
    assert types(events).count("tool") == 12
    assert "12 tool calls" in events[-1]["text"]
    events = run(FakeModel(reply(EDIT), *[reply(text=" ")] * 5))
    assert events[-1]["type"] == "failed"
    assert events[-1]["changes"] == ["Changed tasks.md"]


def test_shows_the_workspace_files_but_not_hidden_ones(run, root):
    run(FakeModel(DONE))
    app = TestClient(main.app, base_url=LOCAL, client=("127.0.0.1", 5000))
    files = {item["path"]: item["text"] for item in app.get(f"{URL}/files").json()}
    assert "Anna" in files["tasks.md"]
    assert not any(".agents" in path for path in files)


@pytest.mark.parametrize(
    ("setup", "headers"),
    [
        ({"client": ("192.168.1.20", 5000)}, {}),
        ({"base_url": "https://agent.example.com"}, {}),
        ({}, {"origin": "https://evil.example"}),
    ],
)
def test_only_this_computer_can_use_the_agent(setup, headers, monkeypatch):
    answered = threading.Event()
    monkeypatch.setattr(router.approvals, "answer", lambda *_: answered.set())
    app = TestClient(main.app, **{"base_url": LOCAL, "client": ("127.0.0.1", 5000)} | setup)
    assert app.post(URL, json={"request": "Do it"}, headers=headers).status_code == 403
    assert app.get(f"{URL}/files", headers=headers).status_code == 403
    allow = app.post(f"{URL}/approvals/x", json={"allow": True}, headers=headers)
    assert allow.status_code == 403
    assert not answered.is_set()
