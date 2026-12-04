# Faster `wiki status --all` for the wiki-lookup skill

## Context

The `wiki-lookup` skill's first step runs `wiki status --all --format json`. It
only reads `name`, `path` and `description` from each row. The command is slow
for two reasons, measured in this container:

1. **Fixed import cost, about 1.2s even with zero wikis.** `wiki --version`
   takes 0.7s, while `status --all` with an empty registry takes 1.9s. The
   import chain is `status` → `lint`/`manifest` → `bundle` → `convert` →
   `images`/`sheets`/`svg`. It loads numpy, imagehash, PIL and openpyxl at
   module top (`-X importtime`: `llm_wiki.status` costs 2.6s cold,
   `llm_wiki.convert` 1.57s).
2. **Per-wiki work the skill never uses.** `wiki_status()`
   (`src/llm_wiki/status.py`) runs `Manifest.scan()`, which takes a SHA-256 of
   every raw file. It also runs `member_owners()` and `members_changed()`, which
   parse the Markdown sources, and `iter_pages()`, which parses YAML and
   pydantic for every page. This cost grows with the number and size of the
   wikis.

User decision: add a `--brief` mode, switch the skill to it, and make the heavy
imports lazy. The full `status --all` keeps its behaviour.

Branch: `feat/m12-fast-status` off `main`. Plan doc:
`docs/superpowers/plans/2026-12-04-llm-wiki-m12-fast-status.md`. Follow the
AGENTS.md workflow: TDD, with a review after each task.

## Task 1: Lazy heavy imports (benefits every command)

Move the third-party imports into the functions that use them. `svg.py` already
does this for cairosvg, and `convert.py` does it for markitdown, pptx and pypdf.

- `src/llm_wiki/images.py`:
  - Drop the top-level `import imagehash` and `from PIL import Image, ImageOps`.
  - Add `from __future__ import annotations`, and import PIL under
    `if TYPE_CHECKING:` for the `Image.Image` annotations.
  - Import inside `_open`, `phash`-style functions, `_jpeg_bytes` and the
    vision-resize function.
  - Move `Image.MAX_IMAGE_PIXELS = 200_000_000` into a small `_pil()` helper
    that each caller uses, so the bomb limit still applies before any open.
- `src/llm_wiki/sheets.py`: import `get_column_letter` inside the function at
  line 44.
- `src/llm_wiki/svg.py`: make `from PIL import Image` lazy in the same way.
- Optionally make `rapidfuzz` in `lint.py` lazy, but only if it stays simple.
  `status` imports `lint` only for `SOURCES_HINT`.
- Test first, in `tests/test_imports.py`: a subprocess runs Python, imports
  `llm_wiki.cli`, `llm_wiki.status` and `llm_wiki.search`, and prints
  `sys.modules`. It asserts that none of `numpy`, `PIL`, `imagehash`, `openpyxl`
  or `rapidfuzz` is in `sys.modules`. A subprocess keeps the test free of the
  modules other tests already imported.
- Check that existing tests which monkeypatch `images.*` still pass. Today grep
  finds none that patch `images.Image` or `images.imagehash`.

## Task 2: `wiki status --all --brief`

- `src/llm_wiki/cli.py` `status()`: add a `--brief` bool option, with the help
  text "With --all: only name, path and description.".
  - `--brief` without `--all` raises `WikiError("--brief needs --all")`, which
    exits 2.
  - With `--all --brief`, build rows with a new `_brief_row(ref)`. Each row
    holds `name` (`ref.name`), `path` (`str(ref.path)`) and `description` (from
    `load_config(ref.path)`). On any exception it returns the same error row as
    `_status_row`: `{"name", "path", "error"}`. Factor that error dict into one
    helper that both functions use.
  - Text output prints `name  path  — description`, or the error line that
    `_echo_status_rows` already prints.
- Import only `llm_wiki.config` and `llm_wiki.registry` on the brief path. Do
  not import `llm_wiki.status`, so the brief path avoids the manifest, bundle
  and lint imports.
- Tests in `tests/test_status.py`, written first:
  - JSON rows for registry and `LLM_WIKI_PATH` wikis hold exactly the keys
    `name`, `path` and `description`;
  - a broken `wiki.toml` gives an error row while the other rows survive;
  - `--brief` without `--all` exits 2;
  - the brief path never calls `Manifest.scan` (monkeypatch it to raise).

## Task 3: Skill, docs, spec

- `src/llm_wiki/templates/skill-wiki-lookup.md` step 1: use
  `wiki status --all --brief --format json`. `allowed-tools`
  `Bash(wiki status *)` still matches.
- `tests/test_skill.py`: update the needle on line 50.
- `README.md`: add `--brief` to the `wiki status` row and its text, and say that
  skills installed before this change should be refreshed with
  `wiki skill install`.
- The spec `docs/superpowers/specs/2026-10-26-llm-wiki-design.md`:
  - §2: update the `wiki status` row and the `status --all` bullet;
  - §7: update the skill step on line 421;
  - §11: add a dated "Done" note with the test count and the timings measured
    before and after.

## Verification

- `.venv/bin/pytest -q`, `ruff check src tests`,
  `ruff format --check src tests`, `pyright`, `prettier --check …` and
  `markdownlint …`, as AGENTS.md lists them.
- Timing in a scratch `LLM_WIKI_HOME` with 0 wikis and with several `wiki init`
  wikis: `time wiki status --all --brief --format json`. The expected result is
  close to `wiki --version` (about 0.7s) and flat as the number of wikis grows.
  Also time `wiki status --all` and `wiki search`, which should be about 1s
  faster from the lazy imports.
- `wiki skill install` into a scratch dir, then check that the rendered skill
  holds the new command.
- No paid `claude` runs are needed.
