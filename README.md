# AI Agent from Scratch

An AI agent in plain Python, without an agent framework. You give it a task, the model decides which
tools to use, and Python checks and runs them. A web page shows every step as it happens.

**Built with:** Python, FastAPI, Pydantic, OpenAI SDK, Ollama, fpdf2, Pytest

| Tab | What it does | What it shows |
|---|---|---|
| Primitive agent | Summarizes a text and creates PDFs | An agent loop without built-in tool calling |
| Generic agent | Reads and changes files, remembers facts, uses skills and runs commands | Built-in tool calling, approvals and a sandbox |

## Run it with Ollama

Free, and everything stays on your computer. Tested on a Mac with 8 GB of memory.

```bash
brew install ollama uv
ollama serve
```

In a second terminal:

```bash
ollama pull llama3.2:3b
git clone https://github.com/kondetisidhartha/ai-agent-from-scratch.git
cd ai-agent-from-scratch
uv run uvicorn agent_from_scratch.main:app --port 8001
```

Open <http://localhost:8001>. The page also has a button to start and stop Ollama.

## Run it with an API key

Any provider with an OpenAI-compatible API works. The key is billed to you, and your text is sent to
the provider.

```bash
cp .env.example .env
```

Put your key in `.env`, then start the app. I have only tested the agent with Ollama.

## Primitive agent

1. The prompt lists the tools and the JSON the model must reply with.
2. The model asks for a tool or gives a final answer.
3. Python checks the reply. If something is wrong, the model is told what and tries again.
4. Python runs the tool and sends the result back. Then the loop repeats.

The loop ends with a final answer, after six tool calls or after four mistakes.

**Safety:** the model that chooses tools only gets the names of the texts, never the original text.
The PDF tool is only offered when the request mentions a PDF. Python chooses the file name and folder,
and rejects answers that claim a PDF that does not exist.

## Generic agent

The model gets its tools through built-in tool calling: `read_file`, `write_file`, `edit_file`,
`store_memory`, `run_command` and `use_skill`. It works in the `workspace` folder, which is copied
from `samples/workspace` the first time. To start again, delete `workspace`.

- **Rules:** `AGENTS.md` in the workspace is part of every prompt.
- **Skills:** each `.agents/skills/<name>/SKILL.md` explains a special task and is loaded when needed.
- **Memory:** the agent saves facts in `memory/` and can read them in later runs.

**Safety:** file tools cannot leave the workspace or change the rules and skills. Every command needs
your approval. On a Mac, commands also run in a sandbox without internet and without access to files in
your home folder. On other systems, approval is the only protection for commands, so read them carefully.

## Tests

The unit tests use a fake model, so they need no LLM:

```bash
uv run pytest
```

The evaluations measure the real model:

```bash
uv run python evals/primitive.py
uv run python evals/generic.py
```

| Agent | What is checked | `llama3.2:3b` |
|---|---|---|
| Primitive | The right tools were used | 13 of 13 |
| Generic | The files or the answer are right | 10 of 12 |

Some of these requests were used to improve the agents. The scripts mark which ones were not.

## Folders

```
src/agent_from_scratch/
  primitive/       The first agent: loop, JSON protocol and checks
  generic/         The second agent: loop, tools, skills, approvals and sandbox
  tools/           Tools of the primitive agent: summarize, create a PDF
  ollama_server/   Status, start and stop of Ollama
  core/            Settings, errors and the LLM connection
  static/          Web page
evals/             Measures the real model
samples/           Text and workspace to try
tests/             Same structure as src
```
