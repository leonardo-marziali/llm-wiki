"""`wiki skill install`: the wiki-lookup, wiki-update and wiki-create skills, and
the CLAUDE.md pointer.
"""

import os
from importlib import resources
from pathlib import Path

from llm_wiki import __version__
from llm_wiki.errors import WikiError

SKILL_NAME = "wiki-lookup"
SKILLS = ("wiki-lookup", "wiki-update", "wiki-create")
STAMP = "llm-wiki-version:"
POINTER_BEGIN = "<!-- llm-wiki pointer: begin -->"
POINTER_END = "<!-- llm-wiki pointer: end -->"


def _template(name: str) -> str:
    return (resources.files("llm_wiki") / "templates" / name).read_text("utf-8")


def user_skills_dir() -> Path:
    """User-level skills dir: $CLAUDE_CONFIG_DIR/skills, else ~/.claude/skills."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(config).expanduser() if config else Path.home() / ".claude"
    return base / "skills"


def render_skill(name: str = SKILL_NAME) -> str:
    """The skill's SKILL.md: its template with the version and fragments filled."""
    return (
        _template(f"skill-{name}.md")
        .replace("{session_source}", _template("skill-session-source.md").strip())
        .replace("{create_steps}", _template("skill-create-steps.md").strip())
        .replace("{version}", __version__)
    )


def render_pointer(wiki_name: str) -> str:
    return _template("claude-pointer.md").replace("{wiki}", wiki_name)


def _check_foreign(path: Path, text: str, force: bool) -> None:
    """Refuse to replace a SKILL.md that has no llm-wiki stamp, unless forced."""
    if force or not path.is_file():
        return
    current = path.read_text(encoding="utf-8")
    if current != text and STAMP not in current:
        raise WikiError(
            f"{path} was not written by llm-wiki; pass --force to replace it"
        )


def install_skill(
    target: Path, name: str = SKILL_NAME, *, force: bool = False
) -> tuple[Path, bool]:
    """Write <target>/<name>/SKILL.md; True when the file changed.

    A SKILL.md without our version stamp was written by someone else and is
    only replaced with ``force``.
    """
    path = Path(target) / name / "SKILL.md"
    text = render_skill(name)
    _check_foreign(path, text, force)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path, True


def install_skills(
    target: Path, *, force: bool = False
) -> list[tuple[str, Path, bool]]:
    """Install every skill in SKILLS; (name, path, changed) for each.

    Checks all of them for a foreign SKILL.md first, so a refusal writes none.
    """
    for name in SKILLS:
        _check_foreign(Path(target) / name / "SKILL.md", render_skill(name), force)
    return [(name, *install_skill(target, name, force=force)) for name in SKILLS]


def write_pointer(project: Path, wiki_name: str) -> tuple[Path, bool]:
    """Put the pointer block in <project>/CLAUDE.md, replacing only an existing
    marked block; True when the file changed.
    """
    path = Path(project) / "CLAUDE.md"
    block = render_pointer(wiki_name)
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    start = current.find(POINTER_BEGIN)
    end = current.find(POINTER_END, start)
    if start != -1 and end != -1:
        tail = current[end + len(POINTER_END) :]
        new = current[:start] + block.rstrip("\n") + tail
    elif current:
        new = current.rstrip("\n") + "\n\n" + block
    else:
        new = block
    if new == current:
        return path, False
    path.write_text(new, encoding="utf-8")
    return path, True
