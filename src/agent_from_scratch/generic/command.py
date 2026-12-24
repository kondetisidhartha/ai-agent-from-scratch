"""Run a shell command with as little power as possible."""

import asyncio
import os
import shutil
import signal
from pathlib import Path
from tempfile import TemporaryDirectory

from .files import PROTECTED

TIMEOUT_SECONDS = 30
MAX_OUTPUT_CHARS = 3000
PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

# Rules for the sandbox that is part of macOS. The last matching rule wins.
SANDBOX = """\
(version 1)
(allow default)
(deny network*)
(deny file-read-data (subpath (param "HOME")))
(allow file-read-data (subpath (param "WORKSPACE")))
(deny file-write*)
(allow file-write* (subpath (param "WORKSPACE")) (subpath (param "TEMP")) (literal "/dev/null"))
(deny file-write* {protected})
"""


def build_command(command: str, root: Path, temp: str) -> list[str]:
    shell = ["/bin/bash", "-c", command]
    if not (sandbox := shutil.which("sandbox-exec")):
        return shell  # Not a Mac: only the user's approval protects the computer.
    protected = " ".join(
        f'(subpath (string-append (param "WORKSPACE") "/{name}"))' for name in PROTECTED
    )
    values = {"HOME": Path.home().resolve(), "WORKSPACE": root, "TEMP": Path(temp).resolve()}
    options = [part for name, value in values.items() for part in ("-D", f"{name}={value}")]
    return [sandbox, "-p", SANDBOX.format(protected=protected), *options, *shell]


async def run_shell(command: str, root: Path) -> str:
    with TemporaryDirectory() as temp:
        process = await asyncio.create_subprocess_exec(
            *build_command(command, root, temp),
            cwd=root,
            # A new environment, so the command cannot see the API key.
            env={"PATH": PATH, "HOME": str(root), "TMPDIR": temp},
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                output, _ = await process.communicate()
        except TimeoutError:
            return f"Stopped after {TIMEOUT_SECONDS} seconds."
        finally:
            # Also stops programs that the command left running in the background.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    text = output.decode(errors="replace").strip()
    if len(text) > MAX_OUTPUT_CHARS:
        text = text[:MAX_OUTPUT_CHARS] + "\n(cut off)"
    return f"Exit code {process.returncode}\n{text or '(no output)'}"
