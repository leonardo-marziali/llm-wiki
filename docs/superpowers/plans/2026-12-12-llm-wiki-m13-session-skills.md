# Session capture skills (M13) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the `wiki-update` and `wiki-create` skills, which turn what a
Claude Code session learned into a source file and ingest it, plus the CLI
support they need: `wikis_dir` and `wiki init` without a path or with
`--dry-run`.

**Architecture:** The skills are package templates rendered and installed by
`skill.py`, like `wiki-lookup`. Two shared fragments (the session source
template and the create steps) are spliced into both skills at render time.
`registry.py` resolves the folder for new wikis; `init.py` gains a dry run that
runs every refusal check and writes nothing. Ingest itself is unchanged: the
skills call `wiki ingest --yes` after the user's explicit yes.

**Tech Stack:** Python 3.12, Typer, pytest, Claude Code skill frontmatter.

**Spec:** `docs/superpowers/specs/2026-10-26-llm-wiki-design.md` §2 (`wiki init`
row, `wiki skill install` row, Registry `wikis_dir` bullet), §7 (the M13
bullets), §11 item 13.

## Global Constraints

- No new dependencies.
- Templates ship as package data, read with `importlib.resources`.
- Exit codes: 0 ok, 1 findings or a refused `--yes`, 2 `WikiError`.
- `config.py` must not import `registry.py` (registry imports config).
- `wiki-create` frontmatter has `disable-model-invocation: true`; `wiki-update`
  does not.
- No skill's `allowed-tools` pre-approves `wiki ingest` or a real `wiki init`.
  `wiki-update` and `wiki-create` allow exactly the string below, with `<skill>`
  the skill's own name, and disallow `Edit`:

  ```text
  Read Grep Glob Write(//tmp/<skill>/**) Bash(wiki status *) Bash(wiki search *) Bash(wiki init --dry-run *)
  ```

- Source file name: `session-<yyyy-mm-dd>-<topic-slug>.md`, in a temp dir.
- Lookups and updates pick at most 3 wikis.
- Markdown prose wraps at 80 columns (Prettier); short, plain sentences.

## Review Focus

1. A foreign `SKILL.md` in any one of the three skill folders: nothing is
   written, not even the other two (Task 3).
2. Registered wikis in different parent folders and no `wikis_dir`:
   `wiki init --name x` exits 2 and says to pass a path or set `wikis_dir`
   (Tasks 1 and 2).
3. `wikis_dir = "~/wikis"` expands the tilde; a relative value is a
   `ConfigError` (Task 1).
4. `wiki init --dry-run` with no git identity and no terminal fails with the
   same `GitError` the real run would, so the skill learns before the yes (Task
   2).
5. `--dry-run` writes nothing: no folder (even when parents are missing), no
   registry entry (Task 2).

---

### Task 1: Resolve the folder for new wikis

**Files:**

- Modify: `src/llm_wiki/config.py` (next to `_user_overrides`)
- Modify: `src/llm_wiki/registry.py`
- Test: `tests/test_config.py`, `tests/test_registry.py`

**Interfaces:**

- Produces: `config.user_wikis_dir() -> Path | None` — the top-level `wikis_dir`
  string of `user_config_file()`, `expanduser()`-ed; `None` when the file or key
  is missing; `ConfigError` when it is not a string or not absolute after
  expansion, or when the TOML is invalid.
- Produces: `registry.wikis_dir() -> Path | None` — `user_wikis_dir()`, else the
  one parent shared by every registry entry whose `wiki.toml` still exists
  (entries from `LLM_WIKI_PATH` do not count), else `None`.
- Produces: `registry.default_wiki_path(name: str) -> Path` —
  `wikis_dir() / name`, or
  `WikiError(f"no folder for new wikis: pass a path or set wikis_dir in {user_config_file()}")`.

- [ ] **Step 1: Write the failing tests**
  - `test_user_wikis_dir_missing_file_is_none`
  - `test_user_wikis_dir_expands_tilde`: `wikis_dir = "~/wikis"` with `HOME` set
    to `tmp_path` → `tmp_path / "wikis"`.
  - `test_user_wikis_dir_relative_is_config_error`: `"wikis"` → `ConfigError`
    matching `wikis_dir`.
  - `test_user_wikis_dir_not_a_string_is_config_error`: `wikis_dir = 3`.
  - `test_wikis_dir_prefers_the_setting`: two wikis registered under
    `tmp_path/a`, setting `tmp_path/b` → `tmp_path/b`.
  - `test_wikis_dir_shared_parent`: `init_wiki` at `tmp_path/w/one` and
    `tmp_path/w/two` → `tmp_path/w` (resolved).
  - `test_wikis_dir_different_parents_is_none`: `tmp_path/a/one`,
    `tmp_path/b/two` → `None`.
  - `test_wikis_dir_ignores_stale_entries`: one live wiki under `tmp_path/a`, a
    registered path under `tmp_path/b` whose folder was deleted → `tmp_path/a`.
  - `test_wikis_dir_empty_registry_is_none`
  - `test_default_wiki_path_refuses_without_a_folder`: `WikiError` matching
    `pass a path or set wikis_dir`.

- [ ] **Step 2: Run them, expect failures**

Run: `.venv/bin/pytest -q tests/test_config.py tests/test_registry.py` Expected:
FAIL (`user_wikis_dir`, `wikis_dir`, `default_wiki_path` missing).

- [ ] **Step 3: Implement the three functions** with the signatures above. Read
      `config.toml` once with the same error handling as `_user_overrides`.

- [ ] **Step 4: Run them, expect passes**

Run: `.venv/bin/pytest -q tests/test_config.py tests/test_registry.py` Expected:
PASS

- [ ] **Step 5: Commit**

```bash
git add src/llm_wiki/config.py src/llm_wiki/registry.py tests/test_config.py tests/test_registry.py
git commit -m "feat: resolve the folder for new wikis from wikis_dir or the registry"
```

### Task 2: `wiki init` without a path, and `--dry-run`

**Files:**

- Modify: `src/llm_wiki/init.py` (`init_wiki`)
- Modify: `src/llm_wiki/cli.py` (`init`)
- Test: `tests/test_init.py`

**Interfaces:**

- Consumes: `registry.default_wiki_path(name)` (Task 1).
- Produces: `init_wiki(..., dry_run: bool = False) -> InitResult`. With
  `dry_run`, it runs every check the real run runs, in the same order: existing
  wiki → re-register checks (`_reregister` without `register`), not empty, name
  valid and free, inside `.git`, git identity. It returns the `InitResult` the
  real run would return and touches nothing on disk or in the registry. In a dry
  run a missing identity raises `GitError` when `ask_identity` is `None`, and
  never calls `ask_identity`.
- Produces CLI:
  `wiki init [PATH] --name N --profile P --description D --dry-run`. Without
  `PATH`, `--name` is required
  (`WikiError("pass a path, or --name to create the wiki under wikis_dir")`) and
  the path is `default_wiki_path(name)`. Dry-run output, one line:
  - `would create wiki {name} at {path}`, plus
    `inside existing git repository {repo} (each ingest switches its branch)`
    when there is a host repo;
  - `would register existing wiki {name} at {path}`.

- [ ] **Step 1: Write the failing tests**
  - `test_dry_run_writes_nothing`: path `tmp_path/x/y/w` (parents missing) →
    result `created is True`, `not (tmp_path / "x").exists()`,
    `registry.registered_path("w") is None`.
  - `test_dry_run_existing_wiki_reports_register`: after a real init,
    `created is False`, registry unchanged.
  - `test_dry_run_refuses_like_init`: non-empty dir
    (`not empty and not a wiki`), taken name (`already registered`), invalid
    name.
  - `test_dry_run_missing_identity_without_ask`: drop the `GIT_*` env vars and
    point `GIT_CONFIG_GLOBAL` at an empty file → `GitError`, nothing written.
  - `test_cli_init_without_path_uses_wikis_dir`: `wikis_dir` set in
    `$LLM_WIKI_HOME/config.toml` → `wiki init --name acme` creates
    `<wikis_dir>/acme`, output `created wiki acme at …`.
  - `test_cli_init_without_path_or_name_exit_2`
  - `test_cli_init_without_path_no_folder_exit_2`: wikis in two parents, no
    setting → exit 2, stderr has `set wikis_dir`.
  - `test_cli_init_dry_run_messages`: standalone → exactly
    `would create wiki acme at {path}`; inside a `git init`-ed host → the host
    suffix; on an existing wiki → `would register existing wiki`.

- [ ] **Step 2: Run them, expect failures**

Run: `.venv/bin/pytest -q tests/test_init.py` Expected: FAIL (`dry_run` unknown,
`PATH` required).

- [ ] **Step 3: Implement.** In `init_wiki`, return early after the identity
      check when `dry_run`; split `_reregister` so its checks run without
      `register`. In `cli.init`, make `path` an optional argument, add
      `--dry-run`, and print the lines above.

- [ ] **Step 4: Run the init tests and the full suite**

Run: `.venv/bin/pytest -q` Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/llm_wiki/init.py src/llm_wiki/cli.py tests/test_init.py
git commit -m "feat: let wiki init default the path and preview with --dry-run"
```

### Task 3: The `wiki-update` and `wiki-create` skills

**Files:**

- Create: `src/llm_wiki/templates/skill-wiki-update.md`
- Create: `src/llm_wiki/templates/skill-wiki-create.md`
- Create: `src/llm_wiki/templates/skill-session-source.md` (fragment)
- Create: `src/llm_wiki/templates/skill-create-steps.md` (fragment)
- Modify: `src/llm_wiki/templates/skill-wiki-lookup.md`
- Modify: `src/llm_wiki/skill.py`, `src/llm_wiki/cli.py` (`skill_install`)
- Test: `tests/test_skill.py`

**Interfaces:**

- Consumes: `wiki init --dry-run --name N …` and its output lines (Task 2).
- Produces: `skill.SKILLS = ("wiki-lookup", "wiki-update", "wiki-create")`;
  `render_skill(name: str = SKILL_NAME) -> str` reads `skill-{name}.md` and
  replaces `{version}`, `{session_source}` and `{create_steps}` (the two
  fragments' text); `install_skill(target, name=SKILL_NAME, *, force=False)`
  keeps its behaviour; new `install_skills` (signature below) checks all three
  for a foreign file first, raises `WikiError` (naming the path and `--force`)
  before writing any, then installs each:

  ```python
  def install_skills(target: Path, *, force: bool = False) -> list[tuple[str, Path, bool]]: ...
  ```

- CLI `wiki skill install` prints one line per skill:
  `{name} {version} installed at {path}` or `… already installed at …`.
  `--force` help: "Replace skills llm-wiki did not write."

**Skill bodies (what each must say; wording is the implementer's, in the house
style):**

- `skill-session-source.md`: the source template. Headings, in order:
  `# <topic>`, then a line
  `Session summary from <repo> on branch <branch>, <yyyy-mm-dd>.`, then
  `## Facts` (each bullet starts `As-is:` or `To-be:`), `## Decisions` (decision
  and its reason), `## Conventions and commands`, `## Open questions`,
  `## Evidence` (file paths, commits, commands run). Rules: only lasting
  knowledge; no secrets, tokens, personal data or small talk; a guess is kept
  only marked `Unverified:`; one file per target wiki holding only what fits
  that wiki's description.
- `skill-create-steps.md`: propose a kebab-case name not in
  `wiki status --all --brief --format json`; a one-line description saying what
  belongs and what does not; profile `software` unless the content is not about
  software (`general`). Run
  `wiki init --dry-run --name <name> --profile <p> --description "<d>"`
  (`--dry-run` first, so the pre-approval matches). Show the name, description,
  profile and path, with a warning when the output names a host repo. After the
  yes, run the same command without `--dry-run`. If the dry run says to set
  `wikis_dir`, ask the user for a folder and pass `<folder>/<name>` as the path.
- `skill-wiki-update.md`: description in the third person, ≤ 1,024 chars, starts
  "Captures"; triggers: the user asks to save, capture or update the wiki with
  what the session learned, or accepts an offer to. Steps:
  1. If nothing lasting was learned, say "nothing worth capturing" and stop.
  2. `wiki status --all --brief --format json`; pick wikis by description, at
     most 3, preferring the wiki a repo `CLAUDE.md` pointer names.
  3. Write one source per wiki with the Write tool, named
     `session-<yyyy-mm-dd>-<topic-slug>.md`, in a temp dir, using
     `{session_source}`.
  4. `wiki status --wiki <name> --format json`; name any `inbox` or `pending`
     items, which the ingest takes too.
  5. When no wiki fits, follow `{create_steps}` inside the same plan.
  6. Show the plan (each wiki, its file, the pending items, a new wiki if any)
     and wait for an explicit yes. Never run unasked; a yes covers only the plan
     shown.
  7. Per wiki, one at a time: `wiki ingest --wiki <name> --yes <file>`, as its
     own Bash call with a 10-minute timeout.
  8. Report each outcome: the commit, or that lint failed and the run rolled
     back; undo of an accepted run is a `git revert` in the wiki.
- `skill-wiki-create.md`: `disable-model-invocation: true`; description starts
  "Creates"; steps: write the source (`{session_source}`), then
  `{create_steps}`, show the plan, wait for the yes, init, ingest with `--yes`
  (10-minute timeout), report.
- `skill-wiki-lookup.md`: replace the `wiki ingest --note "…"` suggestion: when
  the answer was "not in wiki", or the chat then found new verified facts, offer
  to run `wiki-update`; never run it unasked.

- [ ] **Step 1: Write the failing tests** (`frontmatter()` helper exists)
  - `test_all_skills_render_and_stamp`: for each name in `SKILLS`,
    `fm["name"] == name`, `fm["metadata"] == {"llm-wiki-version": __version__}`,
    description ≤ 1,024 chars, no `{` placeholders left in the text.
  - `test_invocation_rules`: `fm.get("disable-model-invocation") is True` for
    `wiki-create` only.
  - `test_no_skill_preapproves_ingest_or_init`: for each skill,
    `"wiki ingest" not in fm["allowed-tools"]` and every `wiki init` entry in it
    contains `--dry-run`; update and create allowed-tools equal the Global
    Constraints string; `fm["disallowed-tools"] == "Edit"` for both.
  - `test_update_body_rules`: needles `"nothing worth capturing"`,
    `"at most 3"`, `"session-<yyyy-mm-dd>-<topic-slug>.md"`,
    `"wiki status --wiki <name> --format json"`, `"--yes"`, `"explicit yes"`,
    `"10-minute"`, `"git revert"`, `"wiki init --dry-run"`, `"## Evidence"`,
    `"Unverified:"`.
  - `test_create_body_rules`: `"wiki init --dry-run"`, `"wikis_dir"`,
    `"what belongs and what does not"`, `"## Facts"`, `"explicit yes"`.
  - `test_lookup_offers_update`: `"wiki-update"` in body, `"--note"` not.
  - `test_install_skills_writes_three` and idempotent second run (all `False`).
  - `test_install_skills_foreign_file_writes_nothing`: foreign
    `wiki-create/SKILL.md` → `WikiError` with `--force`; `wiki-lookup/` and
    `wiki-update/` do not exist; with `force=True` all three are written.
  - Update `test_cli_skill_install_project` for three lines, and
    `test_package_data_complete` for the four new templates.
  - Drop the `wiki ingest --note "…"` needle from
    `test_skill_body_carries_the_answer_rules`.

- [ ] **Step 2: Run them, expect failures**

Run: `.venv/bin/pytest -q tests/test_skill.py` Expected: FAIL

- [ ] **Step 3: Write the four templates and the lookup edit; generalise
      `skill.py` and `skill_install`.**

- [ ] **Step 4: Run the suite and the Markdown checks**

Run:
`.venv/bin/pytest -q && prettier --check 'src/**/*.md' && markdownlint 'src/**/*.md'`
Expected: PASS, no findings.

- [ ] **Step 5: Commit**

```bash
git add src/llm_wiki/templates src/llm_wiki/skill.py src/llm_wiki/cli.py tests/test_skill.py
git commit -m "feat: add the wiki-update and wiki-create skills"
```

### Task 4: README and end-to-end test

**Files:**

- Modify: `README.md`
- Modify: `tests/test_e2e_m1.py`

- [ ] **Step 1: Write the failing e2e test** `test_e2e_session_skills_setup`:
      set `wikis_dir`, run `wiki init --dry-run --name kb` (nothing created),
      `wiki init --name kb` (created under `wikis_dir`), then
      `wiki skill install --project <repo>` writes three `SKILL.md` files.

- [ ] **Step 2: Run it** (`.venv/bin/pytest -q tests/test_e2e_m1.py`). It passes
      once Tasks 1–3 are in; if it fails, fix the cause.

- [ ] **Step 3: Update README:**
  - Quick start: `wiki skill install` installs three skills.
  - Commands table: `wiki init` row mentions the optional path and `--dry-run`;
    `wiki skill install` row names the three skills.
  - New section "Capturing a session" after "Caps and consolidate": what each
    skill does, who can invoke it, the yes before any paid call, the Claude Code
    permission prompt for `wiki ingest` and `wiki init`, `--yes` and undo by
    `git revert`, that each capture uses one of the 100 source slots, and
    `wikis_dir` with its fallback. Mention `"Skill(wiki-update)"` for
    `permissions.allow`.
  - Replace the `wiki ingest --note` hint where the README describes "not in
    wiki", if present.

- [ ] **Step 4: Run all checks**

Run:

```sh
.venv/bin/pytest -q && ruff check src tests && ruff format --check src tests && pyright
prettier --check '*.md' 'docs/**/*.md' 'src/**/*.md'
markdownlint '*.md' 'docs/**/*.md' 'src/**/*.md'
```

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add README.md tests/test_e2e_m1.py
git commit -m "docs: describe the session capture skills and wikis_dir"
```

### Task 5: Real run and close

Ask the user before starting. Budget: $2.

- [ ] **Step 1: Scratch setup.** A scratch dir outside the repo, `LLM_WIKI_HOME`
      and `GIT_CONFIG_GLOBAL` (with a `[user]` section) pointed there,
      `wikis_dir` set, one wiki `demo-api` with a description, and
      `wiki skill install --project <scratch-repo>`.
- [ ] **Step 2: Update run.** In `<scratch-repo>`, a first `claude -p` turn
      holds a short invented session (a convention and a decision about
      `demo-api`) and ends with `/wiki-update`; expect a plan and no ingest. A
      `claude -p --continue "yes"` turn, with
      `--allowedTools "Bash(wiki ingest *)"`, ingests. Expect one commit in
      `demo-api` and a `raw/session-…md`.
- [ ] **Step 3: Fallback run.** The same with a session about an unrelated
      topic; expect a proposed new wiki under `wikis_dir`, then init and ingest
      after `yes` (allow `Bash(wiki init *)` too).
- [ ] **Step 4: Done note.** Under spec §11 item 13: date, offline test count,
      both real-run results and total cost. Commit
      `docs: close M13 session capture`.
