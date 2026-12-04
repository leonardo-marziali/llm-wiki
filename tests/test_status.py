import json
from datetime import date

from conftest import PAGE_REL, page_text
from typer.testing import CliRunner

from llm_wiki.cli import app
from llm_wiki.registry import WikiRef
from llm_wiki.status import wiki_status

runner = CliRunner()


def init(path, name):
    res = runner.invoke(app, ["init", str(path), "--name", name])
    assert res.exit_code == 0, res.output


def test_status_counts_on_fresh_wiki(tmp_path):
    init(tmp_path / "demo", "demo")
    ref = WikiRef("demo", tmp_path / "demo", "path")
    st = wiki_status(ref, today=date(2026, 10, 26))
    assert st.name == "demo"
    assert st.sources == 0
    assert st.max_sources == 100
    assert st.pages == 2
    assert st.max_pages == 500
    assert st.sections
    assert all(v == 0 for v in st.sections.values())
    assert st.stale == []
    assert st.inbox == 0
    assert st.quarantined == 0
    assert st.pending == {"new": 0, "changed": 0, "deleted": 0}
    assert len(st.last_log) == 1
    assert st.last_log[0].startswith("## [")
    assert "init" in st.last_log[0]


def test_status_counts_pending_raw_and_inbox(tmp_path, make_wiki):
    root = make_wiki(tmp_path)
    (root / "raw/docs/new.md").write_text("new\n", encoding="utf-8")
    (root / "raw/docs/guide.md").write_text("changed\n", encoding="utf-8")
    (root / "inbox").mkdir(exist_ok=True)
    (root / "inbox/.gitkeep").write_text("")
    (root / "inbox/a.pdf").write_text("x")
    (root / "inbox/b.pdf").write_text("x")
    q = root / ".wiki/quarantine"
    q.mkdir(parents=True)
    (q / "bad.txt").write_text("x")
    (q / "bad.txt.reason.json").write_text("{}")
    (root / "wiki" / PAGE_REL).write_text(
        page_text(
            "conventions.git-flow",
            "Git flow",
            "# Git flow\n",
            review_after="2026-01-02",
        ),
        encoding="utf-8",
    )
    st = wiki_status(WikiRef("Acme", root, "path"), today=date(2026, 10, 26))
    assert st.sources == 1
    assert st.pending == {"new": 1, "changed": 1, "deleted": 0}
    assert st.inbox == 2
    assert st.quarantined == 1
    assert st.pages == 3
    assert st.sections["conventions"] == 1
    assert st.stale == ["conventions.git-flow"]


def test_status_all_lists_registry_and_env_wikis(tmp_path, monkeypatch):
    init(tmp_path / "one", "one")
    init(tmp_path / "two", "two")
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all"])
    assert res.exit_code == 0, res.output
    assert "one" in res.output
    assert "two" in res.output
    assert "sources 0/100" in res.output
    assert "pages 2/500" in res.output
    # env-only wiki
    (tmp_path / "envw").mkdir()
    init(tmp_path / "envw", "envw")
    reg = tmp_path / "home" / "wikis.toml"
    reg.write_text(
        "".join(
            ln for ln in reg.read_text().splitlines(True) if not ln.startswith('"envw"')
        )
    )
    monkeypatch.setenv("LLM_WIKI_PATH", str(tmp_path / "envw"))
    res = runner.invoke(app, ["status", "--all", "--format", "json"])
    assert res.exit_code == 0, res.output
    names = {d["name"] for d in json.loads(res.output)}
    assert names == {"one", "two", "envw"}


def test_status_all_survives_broken_wiki(tmp_path, monkeypatch):
    init(tmp_path / "good", "good")
    init(tmp_path / "bad", "bad")
    (tmp_path / "bad" / "wiki.toml").write_text("not = [valid", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all"])
    assert res.exit_code == 0, res.output
    assert "error:" in res.output
    assert "good" in res.output
    assert "pages 2/500" in res.output


def test_no_wiki_resolves_exit_2(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    res = runner.invoke(app, ["status"])
    assert res.exit_code == 2
    assert res.stderr.startswith("error: no wiki found")


def test_status_non_utf8_log_does_not_crash(tmp_path, monkeypatch):
    init(tmp_path / "demo", "demo")
    log = tmp_path / "demo" / "wiki" / "log.md"
    log.write_bytes(log.read_bytes() + b"\xff\n")
    st = wiki_status(
        WikiRef("demo", tmp_path / "demo", "path"), today=date(2026, 10, 26)
    )
    assert st.last_log == ["error: log.md not valid UTF-8"]
    monkeypatch.chdir(tmp_path / "demo")
    res = runner.invoke(app, ["status"])
    assert res.exit_code == 0, res.output
    assert "error: log.md not valid UTF-8" in res.output


def test_status_all_non_utf8_log_keeps_all_rows(tmp_path, monkeypatch):
    init(tmp_path / "a", "a")
    init(tmp_path / "b", "b")
    log = tmp_path / "a" / "wiki" / "log.md"
    log.write_bytes(log.read_bytes() + b"\xff\n")
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all", "--format", "json"])
    assert res.exit_code == 0, res.output
    assert {d["name"] for d in json.loads(res.output)} == {"a", "b"}


def test_status_all_catches_any_exception_per_wiki(tmp_path, monkeypatch):
    import llm_wiki.status as status_mod

    init(tmp_path / "good", "good")
    init(tmp_path / "bad", "bad")
    real = status_mod.wiki_status

    def flaky(ref, today=None):
        if ref.name == "bad":
            raise RuntimeError("boom")
        return real(ref, today)

    monkeypatch.setattr(status_mod, "wiki_status", flaky)
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all"])
    assert res.exit_code == 0, res.output
    assert "error: boom" in res.output
    assert "good" in res.output
    assert "pages 2/500" in res.output


def test_status_near_cap(tmp_path):
    init(tmp_path / "demo", "demo")
    root = tmp_path / "demo"
    ref = WikiRef("demo", root, "path")
    assert wiki_status(ref).near_cap == []
    toml = root / "wiki.toml"
    toml.write_text(
        toml.read_text(encoding="utf-8") + "\n[caps]\nmax_pages = 5\n",
        encoding="utf-8",
    )
    (root / "wiki" / "a.md").write_text(
        page_text("a", "A", "# A\n", type_="overview"), encoding="utf-8"
    )
    (root / "wiki" / "b.md").write_text(
        page_text("b", "B", "# B\n", type_="overview"), encoding="utf-8"
    )
    st = wiki_status(ref)
    assert st.pages == 4
    assert st.near_cap == ["pages 4/5: run `wiki consolidate`"]
    res = runner.invoke(app, ["status", "--wiki", str(root)])
    assert "near cap: pages 4/5: run `wiki consolidate`" in res.output
    (root / "wiki" / "b.md").unlink()
    res = runner.invoke(app, ["status", "--wiki", str(root)])
    assert "near cap" not in res.output


def test_status_counts_a_page_and_its_images_as_one_source(tmp_path, make_png):
    root = tmp_path / "w"
    init(root, "w")
    (root / "raw/guide").mkdir(parents=True)
    (root / "raw/guide.md").write_text("![](a.png)\n![](b.png)\n", encoding="utf-8")
    make_png(root / "raw/guide/a.png")
    make_png(root / "raw/guide/b.png", rects=((0, 0, 9, 9),))
    res = wiki_status(WikiRef(name="w", path=root, origin="path"))
    assert res.pending == {"new": 1, "changed": 0, "deleted": 0}


def test_status_all_brief_lists_name_path_description(tmp_path, monkeypatch):
    from llm_wiki.manifest import Manifest

    init(tmp_path / "one", "one")
    (tmp_path / "envw").mkdir()
    init(tmp_path / "envw", "envw")
    reg = tmp_path / "home" / "wikis.toml"
    reg.write_text(
        "".join(
            ln for ln in reg.read_text().splitlines(True) if not ln.startswith('"envw"')
        )
    )
    monkeypatch.setenv("LLM_WIKI_PATH", str(tmp_path / "envw"))

    def no_scan(*a, **k):
        raise AssertionError("--brief must not scan raw/")

    monkeypatch.setattr(Manifest, "scan", no_scan)
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all", "--brief", "--format", "json"])
    assert res.exit_code == 0, res.output
    rows = json.loads(res.output)
    assert {r["name"] for r in rows} == {"one", "envw"}
    for r in rows:
        assert set(r) == {"name", "path", "description"}
    res = runner.invoke(app, ["status", "--all", "--brief"])
    assert res.exit_code == 0, res.output
    assert f"one  {(tmp_path / 'one').resolve()}  — " in res.output
    assert "pages" not in res.output


def test_status_all_brief_survives_broken_wiki(tmp_path, monkeypatch):
    init(tmp_path / "good", "good")
    init(tmp_path / "bad", "bad")
    (tmp_path / "bad" / "wiki.toml").write_text("not = [valid", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["status", "--all", "--brief", "--format", "json"])
    assert res.exit_code == 0, res.output
    rows = {r["name"]: r for r in json.loads(res.output)}
    assert "error" in rows["bad"]
    assert "description" in rows["good"]


def test_status_brief_needs_all(tmp_path, monkeypatch):
    init(tmp_path / "demo", "demo")
    monkeypatch.chdir(tmp_path / "demo")
    res = runner.invoke(app, ["status", "--brief"])
    assert res.exit_code == 2
    assert "--brief needs --all" in res.stderr
