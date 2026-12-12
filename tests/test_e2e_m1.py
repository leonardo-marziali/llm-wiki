from datetime import date

from conftest import page_text
from typer.testing import CliRunner

from llm_wiki.cli import app
from llm_wiki.config import load_config
from llm_wiki.index import build_indexes
from llm_wiki.manifest import Manifest, SourceEntry, sha256_file

runner = CliRunner()


def test_e2e_m1(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["init", "demo"]).exit_code == 0
    root = tmp_path / "demo"
    monkeypatch.chdir(root)

    res = runner.invoke(app, ["status"])
    assert res.exit_code == 0, res.output
    assert "sources 0/100" in res.output
    assert "pages 2/500" in res.output
    res = runner.invoke(app, ["lint"])
    assert res.exit_code == 0, res.output

    rel = "raw/docs/guide.md"
    raw = root / rel
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text("# Guide\n\nAlways branch from main.\n", encoding="utf-8")
    sha = sha256_file(raw)
    m = Manifest.load(root)
    m.record(
        SourceEntry(
            path=rel,
            sha256=sha,
            size=raw.stat().st_size,
            mime="text/markdown",
            category="docs",
            first_seen=date(2026, 1, 1),
            status="ingested",
        )
    )
    m.save(root)
    page = root / "wiki/conventions/git-flow.md"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        page_text(
            "conventions.git-flow",
            "Git flow",
            (
                "# Git flow\n\n**TL;DR** Branch from main.\n\n"
                f"We branch from main.[^1]\n\n[^1]: {rel}\n"
            ),
            sources=[(rel, sha)],
            review_after="2099-01-01",
        ),
        encoding="utf-8",
    )
    build_indexes(root, load_config(root))

    res = runner.invoke(app, ["search", "branch"])
    assert res.exit_code == 0, res.output
    assert "conventions.git-flow" in res.output
    res = runner.invoke(app, ["lint"])
    assert res.exit_code == 0, res.output
    res = runner.invoke(app, ["status"])
    assert res.exit_code == 0, res.output
    assert "sources 1/100" in res.output
    assert "pages 3/500" in res.output


def test_e2e_m9_describe_rename_move(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app, ["init", "demo"]).exit_code == 0
    res = runner.invoke(app, ["describe", "Team notes.", "--wiki", "demo"])
    assert res.exit_code == 0, res.output
    res = runner.invoke(app, ["rename", "notes", "--wiki", "demo"])
    assert res.exit_code == 0, res.output
    res = runner.invoke(app, ["move", "moved/notes", "--wiki", "notes"])
    assert res.exit_code == 0, res.output
    root = tmp_path / "moved" / "notes"
    assert not (tmp_path / "demo").exists()

    res = runner.invoke(app, ["status", "--wiki", "notes"])
    assert res.exit_code == 0, res.output
    assert "Team notes." in res.output
    res = runner.invoke(app, ["lint", "--wiki", "notes"])
    assert res.exit_code == 0, res.output
    cfg = load_config(root)
    assert (cfg.name, cfg.description) == ("notes", "Team notes.")
    log = subprocess.run(
        ["git", "-C", str(root), "log", "--format=%s"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    assert log[:2] == ["chore: rename wiki demo to notes", "chore: describe wiki demo"]
    assert (
        (root / "AGENTS.md")
        .read_text(encoding="utf-8")
        .startswith("# notes: wiki rules\n\nTeam notes.\n")
    )


def test_e2e_session_skills_setup(tmp_path, monkeypatch):
    wikis = tmp_path / "wikis"
    wikis.mkdir()
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "config.toml").write_text(f'wikis_dir = "{wikis}"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    res = runner.invoke(app, ["init", "--dry-run", "--name", "kb"])
    assert res.exit_code == 0, res.output
    assert f"would create wiki kb at {wikis / 'kb'}" in res.output
    assert not (wikis / "kb").exists()

    res = runner.invoke(app, ["init", "--name", "kb"])
    assert res.exit_code == 0, res.output
    assert (wikis / "kb" / "wiki.toml").is_file()

    repo = tmp_path / "repo"
    repo.mkdir()
    res = runner.invoke(app, ["skill", "install", "--project", str(repo)])
    assert res.exit_code == 0, res.output
    for name in ("wiki-lookup", "wiki-update", "wiki-create"):
        assert (repo / ".claude" / "skills" / name / "SKILL.md").is_file()
