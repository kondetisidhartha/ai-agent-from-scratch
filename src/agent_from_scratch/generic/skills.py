"""Skills: instructions for special tasks, which the model only loads when it needs them."""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    instructions: str


def find_skills(root: Path) -> dict[str, Skill]:
    """A skill is a folder with a SKILL.md file that starts with a name and a description."""
    skills = {}
    for path in sorted((root / ".agents" / "skills").glob("*/SKILL.md")):
        try:
            _, header, instructions = path.read_text(encoding="utf-8").split("---", 2)
            data = yaml.safe_load(header)
            skill = Skill(str(data["name"]), str(data["description"]), instructions.strip())
        except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError):
            continue  # A broken skill should not stop the agent.
        skills[skill.name] = skill
    return skills
