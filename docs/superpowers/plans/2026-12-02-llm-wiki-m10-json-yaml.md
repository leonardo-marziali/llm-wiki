# M10: JSON and YAML sources Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `wiki ingest` accepts `.json`, `.yaml` and `.yml` config and spec
files.

**Architecture:** A new module `structured.py` turns the file's text into a
Markdown body. A small file becomes one fenced code block with the raw text. A
large file becomes one `## <key>` section per top-level key, and the existing
splitter in `convert.py` already cuts at `##` headings. `convert.py` routes the
three suffixes to the new module. Prompts learn a key-path locator.

**Tech Stack:** Python 3.12, `json` (stdlib), `pyyaml` (already a dependency),
pytest.

**Spec:** `docs/superpowers/specs/2026-10-26-llm-wiki-design.md` §5 step 3. The
design was agreed in the session plan
`/home/node/.claude/plans/i-want-to-add-cheerful-boole.md`. Task 3 copies it
into the spec.

## Global Constraints

- No new dependencies.
- In scope: hand-written configs and specs (OpenAPI, k8s, CI, settings). Out of
  scope: data exports, and record arrays as tables.
- Small files keep the raw text byte for byte: never re-serialise them.
- Converter names are `json` and `yaml`. The flag for a file that does not parse
  is `invalid-structure`.
- A parse failure never refuses the source. It is converted as text and flagged.
- `.postman_environment.json` stays refused (`never_ingest`).
- Prompt tuning goes into `src/llm_wiki/prompts/plan.md`. Only the extraction
  table for new wikis goes into `src/llm_wiki/templates/AGENTS.md`.
- Branch `feat/m10-json-yaml`. Conventional Commits. Stage only the files each
  task names. Never stage `.devcontainer/devcontainer.json` or `.env.example`:
  they are the user's own pending edits.

## Review Focus

1. **Text that contains a triple-backtick fence** (a YAML block scalar holding
   Markdown) must not close the code block early. Use a fence one backtick
   longer than the longest backtick run in the text. Tested in Task 1.
2. **YAML with custom tags** (CloudFormation `!Ref`, `!Sub`, GitLab
   `!reference`) is valid config. It must not get `invalid-structure`, so the
   check uses a SafeLoader subclass that accepts any tag. Tested in Task 1.
3. **An empty file**, `{}`, or a large top-level JSON scalar must not crash. The
   result is one fenced block with no flag. Tested in Task 1.
4. **A top-level key holding a newline, `#` or backticks** must not break the
   `##` heading line. Newlines become spaces. Tested in Task 1.
5. **A secret in a config value** (`"api_key": "…"`, `password: …`) is redacted
   in every converted output, parts included. Tested in Task 2.

---

### Task 1: `structured.py`, the JSON/YAML body builder

**Files:**

- Create: `src/llm_wiki/structured.py`
- Test: `tests/test_structured.py`

**Interfaces:**

- Produces:

  ```python
  to_markdown(text: str, suffix: str, limit: int) -> tuple[str, str, list[str]]
  ```

  It returns `(converter, body, flags)`.
  - `suffix` is lowercase: `.json`, `.yaml` or `.yml`.
  - `converter` is `"json"` or `"yaml"`.
  - `limit` is `caps.split_chars`.

Rules (binding):

- **Fence:** `fence(text)` returns a backtick run of length
  `max(3, longest run in text + 1)`. The block is `f"{f}{lang}\n{text}\n{f}\n"`,
  with `text` stripped of one trailing newline. `lang` is `json` or `yaml`.
- **Validity:**
  - JSON: `json.loads`.
  - YAML: `yaml.load_all` with a `_AnyTagLoader(yaml.SafeLoader)` that registers
    `add_multi_constructor("", …)` and builds the plain node (scalar, sequence
    or mapping) for any unknown tag. Force the generator with `list(...)`.
  - Any `ValueError` or `yaml.YAMLError` adds `invalid-structure` and returns
    the small form, whatever the size.
- **Small form:** used when `len(text) <= limit`, the file is invalid, or there
  is no top-level structure to split on. The body is `fence_block(text, lang)`.
- **Large JSON:**
  - A top-level object becomes one `## {key}` section per key. Each holds the
    fenced `json.dumps(value, indent=2, ensure_ascii=False)`.
  - A top-level list is grouped greedily into runs whose dumped size stays at or
    under `limit // 2`. Each run becomes `## [i..j]`, with 0-based inclusive
    indices, holding the fenced dumped sub-list.
  - Anything else gets the small form.
- **Large YAML:** split the raw lines, keeping comments, before:
  - a document marker line (`---`, optionally followed by content);
  - a column-0 key line matching `^[^\s#\-][^:\n]*:`.

  Section titles are the key text before the first `:`, or `document N`
  (1-based) for a marker. Lines before the first boundary join the first
  section. Each section is `## {title}` plus `fence_block(chunk, "yaml")`.

- **Heading text:** `" ".join(str(key).split())`, so newlines and runs of spaces
  collapse to one space.

- [ ] **Step 1: Write the failing tests** in `tests/test_structured.py`:
  - `test_small_json_is_raw_in_one_fence`:
    `to_markdown('{"a": 1}\n', ".json", 1000)` returns
    `("json", '```json\n{"a": 1}\n```\n', [])`.
  - `test_small_yaml_and_yml`: `.yaml` and `.yml` both give converter `yaml` and
    a ` ```yaml ` fence. The raw text, comments included, is a substring of the
    body.
  - `test_fence_longer_than_inner_backticks`: for text holding ` ``` ` (a block
    scalar), the body starts with ` `yaml ` and ends with `` `\n ``.
  - `test_large_json_object_sections`: for an object with keys `info`, `paths`
    and `components` and `limit=200`, the body holds exactly three level-2
    heading lines, in key order, and each is followed by a ` ```json ` block.
  - `test_large_json_list_chunks`: a list of 50 dicts with `limit=400` gives two
    or more `## [` headings. The first starts at `## [0..`, and the index ranges
    are contiguous and cover 0..49.
  - `test_large_yaml_splits_at_keys_and_documents`:
    `"# top comment\na: 1\nb:\n  c: 2\n---\nd: 3\n"` with `limit=10` gives the
    headings `a`, `b`, `document 2` and `d`. `# top comment` stays in the `a`
    section.
  - `test_custom_tags_are_valid`: `"Value: !Ref Bucket\n"` gives flags `[]`.
  - `test_invalid_json_and_yaml_flagged_not_refused`: `'{"a": '` as `.json` and
    `"a: [1, 2\n"` as `.yaml` both give `["invalid-structure"]` and the small
    form, even with `limit=1`.
  - `test_empty_and_scalar_inputs`: `""` (yaml), `"{}"` (json) and
    `'"' + "x" * 50 + '"'` (json, `limit=10`) each give one fence and no
    heading.
  - `test_heading_collapses_newlines`: a large JSON object with key `"a\nb"`
    gives the heading line `## a b`.
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_structured.py -q`. Expected:
      it fails at collection (`ModuleNotFoundError: llm_wiki.structured`).
- [ ] **Step 3: Implement** `to_markdown` and the private helpers `fence_block`,
      `_AnyTagLoader`, `_json_sections` and `_yaml_sections` in
      `src/llm_wiki/structured.py`, following the rules above. Give the module a
      one-line docstring.
- [ ] **Step 4: Run** `.venv/bin/pytest tests/test_structured.py -q`, then
      `ruff check src tests && ruff format --check src tests && pyright`.
      Expected: all pass.
- [ ] **Step 5: Commit**

```bash
git add src/llm_wiki/structured.py tests/test_structured.py
git commit -m "feat: convert JSON and YAML text to fenced markdown"
```

### Task 2: route `.json`, `.yaml` and `.yml` through `convert`

**Files:**

- Modify: `src/llm_wiki/convert.py` (`SUPPORTED` at line 16, `_convert_body` at
  line 275, the call in `convert` at line 339)
- Test: `tests/test_convert.py`, `tests/test_intake.py`, `tests/test_e2e_m3.py`

**Interfaces:**

- Consumes: `structured.to_markdown` from Task 1.
- Produces: `_convert_body(raw_path, suffix, source, sha, out_dir, caps)`. It
  gains a `caps: Caps` parameter, passed from `convert`. Its return shape is
  unchanged. Structured sources return `(converter, body, flags, [])`.

- [ ] **Step 1: Write the failing tests.**
  - In `tests/test_convert.py`:
    - Change `test_unsupported_format_raises` to use `x.xml`, and match
      `\.xml is not supported`.
    - Add `test_json_yaml_supported`, parametrized over

      ```python
      ("c.json", "json"), ("c.yaml", "yaml"), ("c.yml", "yaml"),
      ("C.JSON", "json"), ("C.YML", "yaml"),
      ```

      Small content gives that converter, `parts == 1` and `flags == []`. The
      output holds the raw text inside a fence.

    - Add `test_large_json_split_on_keys`. Use
      `dataclasses.replace(HARD_CAPS, split_chars=3000)` and a JSON object of
      six keys, each about 1,500 characters. Expect `parts >= 2`. Every part
      file is at most 3,000 characters, and every `## <key>` heading appears in
      some part.
    - Add `test_postman_environment_json_still_refused`:
      `x.postman_environment.json` raises `RefusedSource`, matching
      `never ingested`.
  - In `tests/test_intake.py`, extend `test_secret_redacted_in_all_outputs`:
    - Write `raw/docs/cfg.json` (`{"api_key": "<SECRET>"}`) and
      `raw/docs/cfg.yaml` (`password: <SECRET>`).
    - Prepare both. Assert status `ready` and non-empty `redactions`.
    - Raise the `len(files) >= 7` count by the two new primaries.
    - Keep the final loop: `SECRET` appears in no converted file.
    - If the regex set misses `"api_key": "…"`, stop and report. Do not widen
      the regexes silently.
  - In `tests/test_e2e_m3.py`:
    - Add

      ```python
      (inbox / "c2-api.yaml").write_text(
          "openapi: 3.0.0\npaths:\n  /users:\n    get: {}\n"
      )
      ```

    - Add `("c2-api.yaml", "concepts.api")` to `batch`, after `c-sheet.xlsx`.
      Sort order is `c-` < `c2` < `d`.
- [ ] **Step 2: Run** the three changed test files:

  ```sh
  .venv/bin/pytest -q tests/test_convert.py tests/test_intake.py \
    tests/test_e2e_m3.py
  ```

  Expected: the new cases fail with `UnsupportedFormat: .json is not supported`.

- [ ] **Step 3: Implement.**
  - Add `.json`, `.yaml` and `.yml` to `SUPPORTED`.
  - In `_convert_body`, before the image fallthrough, add

    ```python
    if suffix in (".json", ".yaml", ".yml"):
        converter, body, flags = structured.to_markdown(
            read_text(raw_path), suffix, caps.split_chars
        )
        return converter, body, flags, []
    ```

  - Import `structured` with the existing `from . import images, sheets`.
- [ ] **Step 4: Run** `.venv/bin/pytest -q`, then the ruff and pyright checks.
      Expected: the full suite passes.
- [ ] **Step 5: Commit**

```bash
git add src/llm_wiki/convert.py tests/test_convert.py tests/test_intake.py \
  tests/test_e2e_m3.py
git commit -m "feat: ingest JSON and YAML config and spec files"
```

The commit body says that these files used to fail with "not supported".

### Task 3: prompts, template and spec

**Files:**

- Modify: `src/llm_wiki/prompts/plan.md` (the `locator` bullet, about line 38)
- Modify: `src/llm_wiki/templates/AGENTS.md` (the extraction table, about
  line 407)
- Modify: `docs/superpowers/specs/2026-10-26-llm-wiki-design.md` (§5 step 3 and
  §11)
- Test: whatever already reads the prompt and template. Run the whole suite; no
  new test.

Exact copy (binding):

- **`plan.md` locator bullet:** after `` `Sheet1!A1:D20` (…), `` insert a key
  path for a JSON or YAML source, with the examples `paths./users.get` and
  `spec.containers[0].image`.
- **`plan.md`, a new bullet after the locator bullet:**

  ```text
  - A JSON or YAML source is a config or a spec. Plan what it defines:
    components, endpoints, resources, and settings with their values and
    defaults. Never copy whole blocks.
  ```

- **`templates/AGENTS.md`, a new row after `XLSX / CSV`:**

  - Source cell: `JSON / YAML (config, spec)`.
  - Extract cell: "Purpose; the structure by top-level key; endpoints, resources
    and settings with their values and defaults; cite by key path".

  Let Prettier re-pad the table.

- **Spec §5 step 3:**
  - Supported formats become "md/txt (including notes), JSON/YAML, images, pptx,
    xlsx, csv, docx and PDF".
  - Add the bullet: "`.json`/`.yaml`/`.yml`: the raw text in one fenced code
    block. Over `split_chars`, one `##` section per top-level key (JSON values
    re-indented, YAML raw with comments). A section still over the limit is
    hard-cut. A file that does not parse is converted as text and flagged
    `invalid-structure`."
- **Spec §11:** add item 10, "JSON and YAML sources", with a short goal line.
  The "Done" note is written at close, with the real test count and the real-run
  result.

- [ ] **Step 1: Edit** the three files with the copy above.
- [ ] **Step 2: Run** `.venv/bin/pytest -q`, then
      `prettier --check '*.md' 'docs/**/*.md' 'src/**/*.md'` and
      `markdownlint '*.md' 'docs/**/*.md' 'src/**/*.md'`. Expected: all pass. If
      Prettier complains, run `prettier --write` on the touched files.
- [ ] **Step 3: Commit**

```bash
git add src/llm_wiki/prompts/plan.md src/llm_wiki/templates/AGENTS.md \
  docs/superpowers/specs/2026-10-26-llm-wiki-design.md \
  docs/superpowers/plans/2026-12-02-llm-wiki-m10-json-yaml.md
git commit -m "docs: describe JSON and YAML sources in prompts and spec"
```

### Close

- [ ] Run the full check set from `AGENTS.md`.
- [ ] Ask the user before an optional paid run, with a budget of $0.50. The run
      is in a scratch directory, with a scratch `GIT_CONFIG_GLOBAL` and
      `LLM_WIKI_HOME`: `wiki init`, then `wiki ingest` on one small OpenAPI YAML
      and one JSON settings file. Check that the pages cite key-path locators.
- [ ] Write the dated "Done" note under spec §11 item 10: the test count, the
      real-run result and its cost. Commit it as `docs:`.
