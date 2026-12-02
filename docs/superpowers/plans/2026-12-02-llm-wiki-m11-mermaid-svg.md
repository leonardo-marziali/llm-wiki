# M11: Mermaid and SVG sources Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `wiki ingest` accepts `.mmd`/`.mermaid` diagram code and `.svg`
diagrams, standalone or linked from a Markdown page.

**Architecture:** A new module `svg.py` draws an SVG as a Pillow image with
cairosvg and lists its text labels. `images.py` opens `.svg` through it, so
triage, phash and `prepare_for_vision` work unchanged. Adding `.svg` to
`IMAGE_SUFFIXES` then makes SVGs image sources and page-bundle members. A
standalone SVG's converted text lists its labels, because cairosvg does not draw
the `<foreignObject>` labels that Mermaid and draw.io write. Mermaid text goes
in a ` ```mermaid ` fence, split into `## lines N–M` sections when large.

**Tech Stack:** Python 3.12, cairosvg (new dependency; uses the system
`libcairo.so.2`), `xml.etree.ElementTree` (stdlib), Pillow, pytest.

**Spec:** `docs/superpowers/specs/2026-10-26-llm-wiki-design.md` §5 step 3
(Convert) and §11 item 11. The design was agreed in the session plan
`/home/node/.claude/plans/i-want-to-handle-pure-sun.md`.

## Global Constraints

- One new dependency: `cairosvg~=2.8`, already in `pyproject.toml`. Never
  `pip install` by hand; the user reinstalls.
- SVG rendering never fetches a URL other than `data:`: no `file://`, no
  `http(s)://`, no relative paths.
- The rendered long side is at most `images.VISION_MAX_SIDE` (1568), whatever
  size the SVG declares.
- Converter names: `svg` and `mermaid`. An SVG source keeps the `needs-vision`
  flag.
- Suffixes: `.svg`, `.mmd`, `.mermaid`. `.svgz` stays unsupported.
- `claude.py` does not change. Plan calls stay tool-less.
- Prompt tuning goes into `src/llm_wiki/prompts/plan.md`. Only the extraction
  notes for new wikis go into `src/llm_wiki/templates/AGENTS.md`.
- Branch `feat/m11-mermaid-svg`. Conventional Commits. Stage only the files each
  task names.

## Review Focus

1. **An SVG that references a local file or a URL**
   (`<image href="file:///etc/passwd">`, `href="http://…"`, `href="key.png"`)
   must render without reading it. Tested in Task 1.
2. **An SVG declaring a huge size** (`width="100000" height="100000"`) must
   render at no more than 1568 px on the long side, never allocating the full
   size. Tested in Task 1.
3. **A Mermaid export with `width="100%"` and only a `viewBox`** must render at
   the viewBox's proportions, not fail or come out 0×0. Tested in Task 1.
4. **Mermaid text holding a triple-backtick run** (in a note or a label) must
   not close the fence early. `fence_block` already handles it. Tested in
   Task 3.
5. **A secret in an SVG label** (`<text>password=hunter2…</text>`) is redacted
   in the converted text like any source text. Tested in Task 2.

---

### Task 1: `svg.py`, SVG to pixels and labels

**Files:**

- Create: `src/llm_wiki/svg.py`
- Test: `tests/test_svg.py`

**Interfaces:**

- Produces:
  - `render(path: Path) -> PIL.Image.Image`: RGBA on white, long side ≤ 1568.
    Raises `RefusedSource(f"unreadable image: {path.name}")` on any failure.
    When libcairo cannot be loaded, it raises
    `RefusedSource(f"{path.name}: SVG needs libcairo, which is not installed")`.
  - `labels(path: Path) -> list[str]`: text labels in document order, with
    whitespace collapsed, no duplicates and no empty strings. A parse error
    returns `[]`.
  - `unavailable() -> str | None`: `None` when a tiny inline SVG renders, else a
    one-line reason. Used by doctor in Task 5.

- [ ] **Step 0: Confirm cairosvg is installed**

  Run: `.venv/bin/python -c "import cairosvg"`. Expected: no output. If it
  fails, stop and ask the user to run `.venv/bin/pip install -e '.[dev]'`.

- [ ] **Step 1: Write the failing tests**

  Each test writes its SVG to `tmp_path`.
  - `test_render_size`: `<svg width="200" height="100">` with a black rect gives
    `img.size == (200, 100)`.
  - `test_render_viewbox_only`: `<svg width="100%" viewBox="0 0 400 200">` gives
    a size with ratio 2:1, both sides > 0.
  - `test_render_caps_long_side`: `width="100000" height="50000"` gives
    `max(img.size) <= 1568` and a ratio of about 2:1.
  - `test_render_fetches_nothing`: an SVG with three `<image>` elements
    (`file:///…/secret.png`, `http://127.0.0.1:9/x.png`, and `secret.png`
    relative). `secret.png` is a real red PNG next to the SVG. Monkeypatch
    `urllib.request.urlopen` to fail the test if called. The render succeeds,
    and no pixel of the render is red.
  - `test_render_data_uri_allowed`: an `<image href="data:image/png;base64,…">`
    of a red square shows red pixels.
  - `test_render_broken_raises`: `b"<svg"` raises
    `RefusedSource, match="unreadable image"`.
  - `test_render_without_libcairo`: monkeypatch the cairosvg call to raise
    `OSError("no library called cairo")`. `RefusedSource, match="libcairo"`.
  - `test_labels`: an SVG with `<title>Order flow</title>`,
    `<text>API <tspan>Gateway</tspan></text>`, and a
    `<foreignObject><div><span><p>Orders  DB</p></span></div></foreignObject>`.
    Also a `<switch>` with a foreignObject and a fallback `<text>` that both say
    `Queue`. The result is
    `["Order flow", "API Gateway", "Orders DB", "Queue"]`.
  - `test_labels_parse_error_is_empty`: `labels` of `b"<svg"` is `[]`.
  - `test_unavailable_none_when_installed`: `unavailable() is None`.

- [ ] **Step 2: Run them and watch them fail**

  Run: `.venv/bin/pytest tests/test_svg.py -q`. Expected: FAIL with
  `ModuleNotFoundError: llm_wiki.svg`.

- [ ] **Step 3: Implement `svg.py`**

  - `render`:
    1. First read the natural size. Parse with `cairosvg.parser.Tree`
       (`bytestring=data, url_fetcher=_refuse, unsafe=False`). Get the width and
       height cairosvg would use: its `helpers.node_format`, or a scale-1 render
       of a 1×1-capped surface. Pick whichever works on the installed version,
       and keep it in one private `_natural_size` function.
    2. Then call `cairosvg.svg2png` with the same three arguments, plus
       `background_color="white"` and `scale=min(1.0, 1568 / long_side)`.
    3. Open the PNG with Pillow and `.convert("RGBA")`.
  - `_refuse(url, *args, **kwargs)`: returns cairosvg's default fetch result for
    a `data:` URL. For anything else it raises `ValueError` before any I/O.
    cairosvg skips an image whose fetch fails. If the installed version raises
    instead, catch it at the call site and render without the image.
  - Wrap everything in `try`. An `OSError` whose text mentions cairo becomes the
    libcairo message; any other exception becomes `unreadable image`.
  - `labels`: use `ET.fromstring(data)` and walk the tree with local tag names
    (strip `{ns}`):
    - `title`, `desc` and `text` add `" ".join("".join(el.itertext()).split())`;
    - `foreignObject` adds its whole itertext the same way;
    - `text` and `foreignObject` subtrees are not walked again.

    Drop empty strings and duplicates, keeping first-seen order. Catch
    `ET.ParseError` and `ValueError`, and return `[]`.

  - `unavailable`: renders
    `b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"/>'`
    through the same path. It returns `None`, or the error text.

- [ ] **Step 4: Run the tests and watch them pass**

  Run: `.venv/bin/pytest tests/test_svg.py -q`. Expected: all pass. Then run
  `ruff check src tests && pyright`. Expected: clean.

- [ ] **Step 5: Commit**

  ```bash
  git add pyproject.toml src/llm_wiki/svg.py tests/test_svg.py
  git commit -m "feat: render SVG files to images and list their text labels"
  ```

### Task 2: SVG as an image source

**Files:**

- Modify: `src/llm_wiki/images.py` (`triage`, `prepare_for_vision`)
- Modify: `src/llm_wiki/convert.py` (`SUPPORTED`, `IMAGE_SUFFIXES`,
  `_convert_body`, `_image_body`)
- Test: `tests/test_convert.py`, `tests/test_claude.py` (image preparation)

**Interfaces:**

- Consumes: `svg.render`, `svg.labels` (Task 1).
- Produces: `IMAGE_SUFFIXES` includes `".svg"`, and `SUPPORTED` includes
  `".svg"`. The converter is `"svg"`. The body is:

  ```text
  Image: {w}x{h} px. Content not extracted; needs vision.

  Text in the image:

  - {label}
  ```

  or `Text in the image: (no text labels)` when there are none.

- [ ] **Step 1: Write the failing tests**
  - `test_svg_body_lists_labels` (in `test_convert.py`): a 200×100 SVG with
    `<text>Billing</text>` gives `converter == "svg"`,
    `flags == ["needs-vision"]`, and `200x100`, `Text in the image:` and
    `- Billing` in the output.
  - `test_svg_tiny_refused`: a 16×16 SVG raises
    `RefusedSource, match="image too small"`.
  - `test_svg_without_labels`: the output holds `(no text labels)`.
  - `test_svg_label_secret_redacted`: ingest an SVG whose `<text>` holds the
    secret string that `tests/test_e2e_m3.py` uses (`SECRET_TEXT`'s key) through
    `intake` preparation. The converted file no longer holds it. Put this test
    where the existing redaction tests live (`grep -n redact tests/`).
  - `test_prepare_for_vision_svg` (next to the existing `prepare_for_vision`
    tests): a 3000×1500 SVG gives a `.png` file whose long side is ≤ 1568.
  - `test_triage_svg`: `triage` of an SVG gives the right size and a phash. Two
    renders of the same SVG give the same phash.

- [ ] **Step 2: Run them and watch them fail**

  Expected: `UnsupportedFormat` for `.svg`, and `unreadable image` from Pillow.

- [ ] **Step 3: Implement**
  - In `images.py`, add `_open(path: Path) -> Image.Image`. It returns
    `svg.render(path)` for a `.svg` suffix and `Image.open(path)` otherwise.
    `triage` and `prepare_for_vision` use it. Keep the `with` form for Pillow
    files. A rendered image needs no closing, so `_open` can return a context
    manager in both cases (`contextlib.nullcontext` for the SVG). Mind the
    `ImageOps.exif_transpose` call: a rendered image has no EXIF, so it stays a
    harmless no-op.
  - In `convert.py`:
    - add `".svg"` to both sets;
    - in `_convert_body`, route `.svg` before the image fallback. It returns the
      converter `"svg"`, the body `_image_body(raw_path)` plus
      `_svg_labels_block(raw_path)`, the flags `["needs-vision"]` and no extra
      files.

- [ ] **Step 4: Run the tests and watch them pass**

  Run `.venv/bin/pytest -q`. The full suite must pass. If a test that listed the
  supported formats changes, update it.

- [ ] **Step 5: Commit**

  ```bash
  git add src/llm_wiki/images.py src/llm_wiki/convert.py tests/
  git commit -m "feat: ingest SVG diagrams as images with their text labels"
  ```

### Task 3: Mermaid sources

**Files:**

- Modify: `src/llm_wiki/structured.py` (add `mermaid_body`)
- Modify: `src/llm_wiki/convert.py` (`SUPPORTED`, `_convert_body`)
- Test: `tests/test_structured.py`, `tests/test_convert.py`

**Interfaces:**

- Produces: `MERMAID_SUFFIXES = (".mmd", ".mermaid")` and
  `mermaid_body(text: str, limit: int) -> str`, both in `structured.py`. The
  converter name is `"mermaid"`, with no flags.

- [ ] **Step 1: Write the failing tests**
  - `test_mermaid_small_one_fence`:
    `mermaid_body("flowchart LR\n  A-->B\n", 1000)` equals
    `"```mermaid\nflowchart LR\n  A-->B\n```\n"`.
  - `test_mermaid_backticks_lengthen_fence`: text holding ` ``` ` gets a fence
    of 4 backticks.
  - `test_mermaid_large_line_sections`: 400 lines of `N{i}-->N{i+1}` with
    `limit=2000`:
    - every section starts `## lines {a}–{b}` (en dash), with 1-based line
      numbers;
    - the ranges cover lines 1–400 with no gap or overlap;
    - each section is a closed fence no longer than `limit // 2` (one line may
      exceed it on its own);
    - no line is cut.
  - `test_mmd_and_mermaid_supported` (in `test_convert.py`, parametrized over
    both suffixes): `converter == "mermaid"`, and the output holds
    ` ```mermaid `.
  - `test_large_mmd_parts_keep_fences_whole`: an `.mmd` over `split_chars` gives
    more than one part. Every part file has an even number of fence lines.

- [ ] **Step 2: Run them and watch them fail**

- [ ] **Step 3: Implement `mermaid_body`**

  Fence the whole text with `fence_block(text, "mermaid")` when that fits in
  `limit`. Otherwise, group whole lines into chunks of at most `limit // 2`
  characters and emit `_section(f"lines {a}–{b}", chunk, "mermaid")` for each.
  This mirrors `_json_sections`. Route both suffixes in `_convert_body` with
  `_part_limit(_header(source, sha, "mermaid"), caps)` as the limit, like the
  JSON/YAML branch. Add the suffixes to `SUPPORTED`.

- [ ] **Step 4: Run the tests and watch them pass**

  Run: `.venv/bin/pytest -q`.

- [ ] **Step 5: Commit**

  ```bash
  git add src/llm_wiki/structured.py src/llm_wiki/convert.py tests/
  git commit -m "feat: ingest Mermaid diagram files as fenced text"
  ```

### Task 4: SVGs linked from a page, end to end

**Files:**

- Test: `tests/test_bundle.py`, `tests/test_bundle_ingest.py`,
  `tests/test_e2e_m3.py`
- Modify (only if a test shows the need): `src/llm_wiki/bundle.py`,
  `src/llm_wiki/intake.py`

**Interfaces:**

- Consumes: `IMAGE_SUFFIXES` with `.svg` (Task 2).

- [ ] **Step 1: Write the failing tests**
  - `test_bundle.py::test_local_links_names_and_ignored`:
    - `d.svg` is now a link `("d.svg", "d.svg")`, listed before
      `Sub/My Shot.PNG` in page order;
    - drop `"not an image type: d.svg"` from `ignored`;
    - add `![](e.svgz)` to keep the "not an image type" case covered.
  - `test_bundle_ingest.py::test_prepare_attaches_linked_svg`: a page that links
    `diagram.svg` (a real 200×100 SVG) records it as a member and attaches it to
    the plan call's images.
  - `test_e2e_m3.py`: add three sources to the batch, each with its own page id:
    - `c3-flow.mmd`;
    - `e2-arch.svg` (with a `<foreignObject>` label);
    - `e3-page.md`, which links `e3-arch.svg`.

    Assert:
    - each is ingested;
    - the `.svg` source's manifest converter is `svg`;
    - the plan call for `e2-arch.svg` gets one image, and the
      `<untrusted-source-…>` text holds the label;
    - `e3-arch.svg` is a member of `e3-page.md`.

- [ ] **Step 2: Run them and watch them fail** (mainly the bundle expectation).

- [ ] **Step 3: Make them pass**

  Expected to need no source change beyond Task 2. Fix only what a test proves
  wrong. The fake claude reads image paths, not pixels. If `copy_paths` moves
  images next to a page by suffix, check that `.svg` follows.

- [ ] **Step 4: Run the full suite**

  Run: `.venv/bin/pytest -q`. Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add tests/ src/llm_wiki/bundle.py src/llm_wiki/intake.py
  git commit -m "test: cover Mermaid, SVG and page-linked SVG ingest end to end"
  ```

### Task 5: Prompts, template, doctor and README

**Files:**

- Modify: `src/llm_wiki/prompts/plan.md`, `src/llm_wiki/templates/AGENTS.md`,
  `src/llm_wiki/doctor.py`, `README.md`
- Test: `tests/test_doctor.py`

**Interfaces:**

- Consumes: `svg.unavailable()` (Task 1).

- [ ] **Step 1: Write the failing tests**
  - `test_doctor_svg_ok`: `wiki doctor --no-probe --format json` has a check
    `svg` with status `ok`.
  - `test_doctor_svg_warns_without_libcairo`: monkeypatch
    `llm_wiki.svg.unavailable` to return `"no library called cairo"`. The `svg`
    check is `warn` and its message names libcairo. The exit code stays 0.

- [ ] **Step 2: Run them and watch them fail**

- [ ] **Step 3: Implement**
  - `doctor.offline_checks`: after docling, add
    `Check("svg", "ok", "cairosvg renders")` or a `warn` check with the message
    `cannot render SVG ({reason}): SVG sources are refused; install libcairo`.
    Call it through the module (`from llm_wiki import svg`) so the test can
    patch it.
  - `prompts/plan.md`, locator bullet: add
    `` `lines 12–20` or a node id (`OrderSvc`) for a Mermaid source ``. In the
    image clause, an SVG source may name a label it lists. Add one bullet: a
    Mermaid source or an SVG diagram is a diagram. Plan its components and flows
    as `A -> B: label`, and never copy the whole diagram. Facts read only from
    the picture stay `low`. Labels listed in the text count as text (`high` when
    they are plain, e.g. a box name).
  - `templates/AGENTS.md`: next to the JSON/YAML note (line ~412), add one
    bullet for Mermaid and SVG sources in the same voice.
  - `README.md`: add `.mmd`/`.mermaid` and `.svg` to the supported formats, and
    one line saying SVGs need the system libcairo (`wiki doctor` checks it).

- [ ] **Step 4: Run every check**

  Run all six commands from AGENTS.md "Setup and checks". Expected: all clean.

- [ ] **Step 5: Commit**

  ```bash
  git add src/llm_wiki/prompts/plan.md src/llm_wiki/templates/AGENTS.md \
    src/llm_wiki/doctor.py README.md tests/test_doctor.py
  git commit -m "docs: describe Mermaid and SVG sources, check libcairo"
  ```

### Task 6: Close the milestone

- [ ] Ask the user before the real run. Budget: $1.50. Work in a scratch wiki
      with a scratch `GIT_CONFIG_GLOBAL` and `LLM_WIKI_HOME`. Write the sample
      files yourself:
  - a `.mmd` flowchart;
  - a Mermaid-style SVG with `<foreignObject>` labels;
  - a hand-drawn-style SVG (boxes, arrows, `<text>`);
  - a `.md` page that links an SVG.

  Ingest them one per run, then run `wiki lint`. Then run `wiki doctor` and
  check that `svg` is `ok`.

- [ ] Add the dated "Done" note to spec §11 item 11: the test count, the
      real-run result and its cost. Include the known gap: linked SVGs get no
      label list.
- [ ] Commit: `docs: close milestone 11 with its test count and real run`.
