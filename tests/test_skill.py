from importlib import resources
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from llm_wiki import __version__
from llm_wiki.cli import app
from llm_wiki.errors import WikiError
from llm_wiki.init import init_wiki
from llm_wiki.skill import (
    POINTER_BEGIN,
    POINTER_END,
    SKILLS,
    install_skill,
    install_skills,
    render_pointer,
    render_skill,
    user_skills_dir,
    write_pointer,
)

SRC = Path(__file__).parent.parent / "src" / "llm_wiki"


def frontmatter(text: str) -> dict:
    _, fm, _ = text.split("---\n", 2)
    return yaml.safe_load(fm)


def test_description_within_budget():
    desc = frontmatter(render_skill())["description"]
    assert len(desc) <= 1024
    assert "wiki" in desc
    assert desc.startswith("Looks up")  # third person


def test_frontmatter_fields():
    fm = frontmatter(render_skill())
    assert fm["name"] == "wiki-lookup"
    assert fm["allowed-tools"] == (
        "Read Grep Glob Bash(wiki status *) Bash(wiki search *)"
    )
    assert fm["disallowed-tools"] == "Write Edit"
    assert fm["metadata"] == {"llm-wiki-version": __version__}


def test_skill_body_carries_the_answer_rules():
    body = render_skill()
    for needle in (
        "wiki status --all --brief --format json",
        "index.md",
        "_index.md",
        "wiki search",
        "at most 5 pages",
        "[AS-IS]",
        "[TO-BE]",
        "STALE",
        "not in wiki",
    ):
        assert needle in body, needle


def test_user_dir_honours_claude_config_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "cfg"))
    assert user_skills_dir() == tmp_path / "cfg" / "skills"
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert user_skills_dir() == tmp_path / ".claude" / "skills"


def test_install_idempotent(tmp_path):
    path, changed = install_skill(tmp_path)
    assert changed
    assert path == tmp_path / "wiki-lookup" / "SKILL.md"
    before = path.read_bytes()
    assert install_skill(tmp_path) == (path, False)
    assert path.read_bytes() == before


def test_install_upgrades_older_stamp(tmp_path):
    path = tmp_path / "wiki-lookup" / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(render_skill().replace(__version__, "0.0.1"), encoding="utf-8")
    assert install_skill(tmp_path) == (path, True)
    assert path.read_text(encoding="utf-8") == render_skill()


def test_install_refuses_foreign_skill(tmp_path):
    # Review Focus 1
    path = tmp_path / "wiki-lookup" / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text("---\nname: wiki-lookup\n---\nmine\n", encoding="utf-8")
    with pytest.raises(WikiError, match="--force"):
        install_skill(tmp_path)
    assert path.read_text(encoding="utf-8").endswith("mine\n")
    assert install_skill(tmp_path, force=True) == (path, True)


def test_pointer_at_most_15_lines():
    block = render_pointer("payments")
    assert len(block.splitlines()) <= 15
    assert block.startswith(POINTER_BEGIN)
    assert block.rstrip("\n").endswith(POINTER_END)
    assert "`payments`" in block


def test_pointer_replaces_only_marked_block(tmp_path):
    # Review Focus 3
    claude_md = tmp_path / "CLAUDE.md"
    path, changed = write_pointer(tmp_path, "old")
    assert changed
    assert path.read_text(encoding="utf-8") == render_pointer("old")
    head, tail = "# Repo\n\nKeep  this.\n\n", "\n\n## Mine\n\ntext\n"
    claude_md.write_text(
        head + render_pointer("old").rstrip("\n") + tail, encoding="utf-8"
    )
    assert write_pointer(tmp_path, "new") == (claude_md, True)
    text = claude_md.read_text(encoding="utf-8")
    assert text == head + render_pointer("new").rstrip("\n") + tail
    assert write_pointer(tmp_path, "new") == (claude_md, False)


def test_pointer_appended_to_existing_claude_md(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("# Repo\n", encoding="utf-8")
    write_pointer(tmp_path, "w")
    text = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert text == "# Repo\n\n" + render_pointer("w")


def test_cli_skill_install_project(tmp_path):
    r = CliRunner().invoke(app, ["skill", "install", "--project", str(tmp_path)])
    assert r.exit_code == 0, r.output
    skills = tmp_path / ".claude" / "skills"
    for name in SKILLS:
        path = skills / name / "SKILL.md"
        assert f"{name} {__version__} installed at {path}" in r.output
    assert len(r.output.splitlines()) == 3
    r = CliRunner().invoke(app, ["skill", "install", "--project", str(tmp_path)])
    for name in SKILLS:
        path = skills / name / "SKILL.md"
        assert f"{name} {__version__} already installed at {path}" in r.output


def test_cli_skill_install_user(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    r = CliRunner().invoke(app, ["skill", "install"])
    assert r.exit_code == 0, r.output
    assert (tmp_path / "skills" / "wiki-lookup" / "SKILL.md").is_file()


def test_pointer_requires_project(tmp_path, monkeypatch):
    # Review Focus 4
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    r = CliRunner().invoke(app, ["skill", "install", "--pointer"])
    assert r.exit_code == 2
    assert "--pointer needs --project DIR" in r.output
    assert not (tmp_path / "skills").exists()


def test_cli_pointer_names_the_resolved_wiki(tmp_path):
    root = tmp_path / "kb"
    init_wiki(root, name="kb")
    repo = tmp_path / "repo"
    repo.mkdir()
    r = CliRunner().invoke(
        app,
        ["skill", "install", "--project", str(repo), "--pointer", "--wiki", "kb"],
    )
    assert r.exit_code == 0, r.output
    assert "`kb`" in (repo / "CLAUDE.md").read_text(encoding="utf-8")
    assert f"pointer to wiki kb written to {repo / 'CLAUDE.md'}" in r.output


def test_package_data_complete():
    # Review Focus 5: every template and prompt is readable as package data
    pkg = resources.files("llm_wiki")
    files = [
        p.relative_to(SRC).as_posix()
        for d in ("templates", "prompts")
        for p in (SRC / d).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    assert "templates/skill-wiki-lookup.md" in files
    assert "templates/claude-pointer.md" in files
    for name in (
        "skill-wiki-update.md",
        "skill-wiki-create.md",
        "skill-session-source.md",
        "skill-create-steps.md",
    ):
        assert f"templates/{name}" in files, name
    for rel in files:
        assert (pkg / rel).is_file(), rel


def test_skill_body_covers_lookups_across_several_wikis():
    body = " ".join(render_skill().split())
    for needle in (
        "Pick every wiki whose description fits the question, at most 3",
        "--wiki <name> --wiki <other> --format json",
        "for the whole lookup",
        "Name the wiki on each fact",
        "say they conflict",
    ):
        assert needle in body, needle


def capture_tools(name: str) -> str:
    return (
        f"Read Grep Glob Edit(//tmp/{name}/**) Bash(wiki status *) "
        "Bash(wiki search *) Bash(wiki init --dry-run *)"
    )


def flat(text: str) -> str:
    return " ".join(text.split())


def test_all_skills_render_and_stamp():
    assert SKILLS == ("wiki-lookup", "wiki-update", "wiki-create")
    for name in SKILLS:
        text = render_skill(name)
        fm = frontmatter(text)
        assert fm["name"] == name
        assert fm["metadata"] == {"llm-wiki-version": __version__}
        assert len(fm["description"]) <= 1024
        assert "{" not in text, name


def test_capture_descriptions_third_person():
    assert frontmatter(render_skill("wiki-update"))["description"].startswith(
        "Captures"
    )
    assert frontmatter(render_skill("wiki-create"))["description"].startswith("Creates")


def test_invocation_rules():
    for name in SKILLS:
        fm = frontmatter(render_skill(name))
        assert (fm.get("disable-model-invocation") is True) == (
            name == "wiki-create"
        ), name


def test_no_skill_preapproves_ingest_or_init():
    for name in SKILLS:
        fm = frontmatter(render_skill(name))
        tools = fm["allowed-tools"]
        assert "wiki ingest" not in tools, name
        entries = tools.split("Bash(")[1:]
        for entry in entries:
            if entry.startswith("wiki init"):
                assert "--dry-run" in entry, name
    for name in ("wiki-update", "wiki-create"):
        fm = frontmatter(render_skill(name))
        assert fm["allowed-tools"] == capture_tools(name), name
        assert fm["disallowed-tools"] == "Edit", name


def test_update_body_rules():
    body = flat(render_skill("wiki-update"))
    for needle in (
        "nothing worth capturing",
        "at most 3",
        "session-<yyyy-mm-dd>-<topic-slug>.md",
        "wiki status --wiki <name> --format json",
        "--yes",
        "explicit yes",
        "10-minute",
        "git revert",
        "wiki init --dry-run",
        "## Evidence",
        "Unverified:",
        "The new wiki counts toward the 3",
        "the new wiki is the only target",
        "Write its source as in step 3, in `/tmp/wiki-update/<new-name>/`",
        "path and its source file",
        "sources` equals `max_sources`",
        "nothing to do",
        "the wiki's `inbox/`",
        "per-source status",
        "`!`",
    ):
        assert needle in body, needle


def test_create_body_rules():
    body = flat(render_skill("wiki-create"))
    for needle in (
        "wiki init --dry-run",
        "wikis_dir",
        "what belongs and what does not",
        "## Facts",
        "explicit yes",
        "nothing to do",
        "the wiki's `inbox/`",
        "per-source status",
        "The new wiki exists and is empty",
    ):
        assert needle in body, needle


def test_capture_sources_stay_in_the_allowed_folder():
    for name in ("wiki-update", "wiki-create"):
        body = flat(render_skill(name))
        assert f"/tmp/{name}/" in body, name
        other = "wiki-create" if name == "wiki-update" else "wiki-update"
        assert f"/tmp/{other}/" not in body, name


def test_create_steps_refuse_a_host_repo():
    for name in ("wiki-update", "wiki-create"):
        body = flat(render_skill(name))
        for needle in (
            "inside existing git repository",
            "Do not create a wiki there",
            "outside any git repo",
            "--description '<description>'",
            "must not contain `'`",
        ):
            assert needle in body, (name, needle)
        assert "each ingest switches that repo's branch" not in body, name


def test_create_steps_stop_without_a_folder():
    for name in ("wiki-update", "wiki-create"):
        body = flat(render_skill(name))
        assert "no folder outside a git repo" in body, name
        assert "Create no wiki" in body, name


def test_update_says_a_new_wiki_stays_empty():
    body = flat(render_skill("wiki-update"))
    assert "The new wiki `<name>` exists and is empty" in body
    assert "The new wiki stays, empty" in body


def test_lookup_offers_update():
    body = render_skill()
    assert "wiki-update" in body
    assert "--note" not in body


def test_install_skills_writes_three(tmp_path):
    results = install_skills(tmp_path)
    assert [(n, c) for n, _, c in results] == [(n, True) for n in SKILLS]
    for name, path, _ in results:
        assert path == tmp_path / name / "SKILL.md"
        assert path.read_text(encoding="utf-8") == render_skill(name)
    again = install_skills(tmp_path)
    assert [c for _, _, c in again] == [False, False, False]


def test_install_skills_foreign_file_writes_nothing(tmp_path):
    # Review Focus 1
    foreign = tmp_path / "wiki-create" / "SKILL.md"
    foreign.parent.mkdir(parents=True)
    foreign.write_text("---\nname: wiki-create\n---\nmine\n", encoding="utf-8")
    with pytest.raises(WikiError, match="--force") as err:
        install_skills(tmp_path)
    assert str(foreign) in str(err.value)
    assert not (tmp_path / "wiki-lookup").exists()
    assert not (tmp_path / "wiki-update").exists()
    assert foreign.read_text(encoding="utf-8").endswith("mine\n")
    results = install_skills(tmp_path, force=True)
    assert [c for _, _, c in results] == [True, True, True]
    assert foreign.read_text(encoding="utf-8") == render_skill("wiki-create")
