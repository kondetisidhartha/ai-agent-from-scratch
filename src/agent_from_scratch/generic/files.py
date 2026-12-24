"""The workspace: the only folder the agent may work in."""

import shutil
from pathlib import Path

from ..core.errors import RejectedError

SAMPLE = Path(__file__).parents[3] / "samples" / "workspace"
# These files steer the agent. If it could change them, one bad text could change every later run.
PROTECTED = ("AGENTS.md", ".agents")
MAX_FILE_CHARS = 6000


def prepare_workspace(root: Path) -> Path:
    """Create the workspace from the sample the first time. Existing files are never replaced."""
    if not root.exists():
        shutil.copytree(SAMPLE, root) if SAMPLE.is_dir() else root.mkdir(parents=True)
    return root.resolve()


def resolve_path(root: Path, path: str) -> Path:
    """Follow .. and links first, and then check where the path really ends up."""
    target = (root / path).resolve()
    if target == root or not target.is_relative_to(root):
        raise RejectedError(f"'{path}' is not a file in the workspace. Use a path like notes.txt.")
    return target


def resolve_writable_path(root: Path, path: str) -> Path:
    target = resolve_path(root, path)
    # macOS ignores upper and lower case in file names, so compare without it.
    if target.relative_to(root).parts[0].lower() in {name.lower() for name in PROTECTED}:
        raise RejectedError(f"Only the user may change '{path}'.")
    return target


def read_text(root: Path, path: str) -> str:
    target = resolve_path(root, path)
    if not target.is_file():
        names = ", ".join(list_files(root)) or "none"
        raise RejectedError(f"There is no file '{path}'. Files: {names}.")
    try:
        text = target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RejectedError(f"'{path}' is not a text file.") from exc
    if len(text) > MAX_FILE_CHARS:
        raise RejectedError(f"'{path}' is too long to read ({len(text)} characters).")
    return text


def list_files(root: Path) -> list[str]:
    """Ordinary files. Links could point outside, and hidden files are the agent's settings."""
    paths = (
        path.relative_to(root)
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    )
    return [str(path) for path in paths if not any(part.startswith(".") for part in path.parts)]


def take_snapshot(root: Path) -> dict[str, bytes]:
    return {name: (root / name).read_bytes() for name in list_files(root)}


def describe_changes(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """What really changed, according to the disk and not to the model."""
    changes = [f"Created {name}" for name in after if name not in before]
    changes += [
        f"Changed {name}" for name in after if name in before and after[name] != before[name]
    ]
    return changes + [f"Deleted {name}" for name in before if name not in after]
