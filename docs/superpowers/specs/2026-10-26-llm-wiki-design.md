# llm-wiki — design (v1)

## Context

The user wants a personal, general-purpose **LLM wiki** (Karpathy pattern) with
a software-development lean, implemented in Python in `/workspaces/llm-wiki`
(empty repo). It is grounded in the deep-research report _LLM Wikis for
Coding-Agent Context (Oct 2026)_. A previous project, `kbpipe`
(`/tmp/edp-wiki-bulk-ingestion-pipeline`), was a Confluence-specific headless
bulk pipeline: 8+ stages, 1,780 pages, about $310. That is far above the
research's quality ceiling. Parts of it are reused (see §9), but not its
architecture.

**Intent:** curated knowledge that coding agents (Claude Code in the user's app
repos) read during sessions. Agents must make decisions consistent with
conventions, decisions, architecture and requirements they cannot discover from
code alone. Writing stays cheap to operate: one command, one review gate.

**Decisions made in conversation (the user's):**

- The **CLI drives the LLM**: `wiki <verb>` calls headless `claude -p`
  (subscription login, no API key).
- **Many small wikis**, each capped independently, plus a registry so the CLI
  and agents can pick one or search across all.
- **Ingest = one gate at the end**: one command converts, screens, plans, writes
  on a branch, then shows the diff summary for accept or reject.
- **Consumers = coding agents.** They read files directly through a pointer and
  a read-only lookup skill plus `wiki search`. Reads never cost LLM calls.
- **Write approach C: plan → edit.** A tool-less JSON plan is validated by
  Python, then an edit session restricted to the planned files.
- **No third-party vendor integrations.** No Atlassian, MCP or REST exporters.
  Sources are local files only.
- **Location-agnostic wikis.** Each wiki is either its own git repo or a folder
  inside an existing repository (for example an app or project repo); it can
  live at any path and is versioned wherever the user keeps it. `wiki init`
  never initialises or commits inside a host repo. The CLI never assumes a
  location.
- **The lookup skill is installed globally** (user-level skills). It finds wikis
  through the registry or an environment variable, not through repo-specific
  wiring.
- **The CLI is a normal, publishable Python package:** a wheel with its
  templates and prompts as package data, a versioned release, and an installed
  `wiki` entry point. Nothing depends on this source checkout at runtime.

**Calls I made after the builder review:**

- Each claim's as-is/to-be label is set by the plan call when it routes the
  claim to a section, and Python validates it. `decisions/` pages carry an
  `adr_status` field. The `general` profile gets a `proposals/` section for
  to-be content.
- A "changed source" is a file with the same name dropped into `inbox/` again.
  It replaces `raw/<path>` and the manifest records `supersedes_sha`; git keeps
  the old version. "Immutable" means the LLM never edits `raw/`.
- Screening **redacts** secrets and continues, keeping the key name and
  replacing the value with `‹REDACTED:type›`. Only **injection** hits quarantine
  a file; ordinary shell commands in runbooks are not hits, only text addressed
  to an AI or agent. `wiki ingest --trust <file>` releases a false positive.

## Goals / non-goals / anti-goals

- **Goals:** a cited, governed, git-versioned markdown wiki; very few CLI verbs,
  and the daily loop is one command; quality enforced by hard caps taken from
  the research; agents get small, high-signal context on demand.
- **Non-goals (v1):** vendor integrations, ingesting whole code repos (the
  research says do not restate code), embeddings/vector store, a server, a web
  UI, an `ask` command for humans, multi-user concurrency.
- **Anti-goals (failure even if it "works"):**
  - the wiki cites itself (raw sources must be the only evidence);
  - as-is and to-be facts are mixed;
  - secrets or injected instructions reach pages or agent context;
  - always-loaded context grows (the ETH AGENTS.md study);
  - a kbpipe-style multi-stage pipeline the user has to babysit;
  - silent overwrites of contradicting facts.

## 1. Scale caps (hard limits, from the research)

| Limit                         | Value                                                                         | Research basis                                                                                                |
| ----------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Sources per wiki              | **100** hard (warn at 80)                                                     | Karpathy: index-first "works … at ~100 sources"                                                               |
| Images per plan call          | **20** (`max_images_per_part`); over that, a bundle splits into parts         | Cost: one plan call stays inside its $1 budget. The API allows 600 images and 128 MB per request              |
| Pages per wiki                | **500** hard (warn at 400)                                                    | Top of the "100–500 pages" heuristic, which requires sharded indexes plus search (both built in from day one) |
| Pages per section `_index.md` | 100 (warn at 80); over that, split the section                                | v2: flat index holds up to about 100–200                                                                      |
| Top-level `index.md`          | < 100 lines; links to section indexes and hubs only                           | Research §Navigation                                                                                          |
| Page size                     | ≤ 400 lines; split into a hub plus sub-pages                                  | Research §Page contract                                                                                       |
| Pages touched per ingest      | ≤ 15 (typical 3–15)                                                           | Karpathy "10–15 pages"                                                                                        |
| Agent lookup budget           | ≤ 5 pages, about 8k tokens                                                    | Research kb-context                                                                                           |
| Always-loaded context         | skill description only (≤ 1,024 chars); optional CLAUDE.md pointer ≤ 15 lines | ETH study / research guardrails                                                                               |

- `wiki.toml` may **lower** these caps but never raise them; the hard maxima are
  constants in `caps.py`.
- **At cap:** ingest still allows updates to existing pages, but the plan
  validator rejects new pages. The CLI then suggests `wiki consolidate` or
  starting a new wiki.
- **Large single sources:** a converted text over about 80k chars is split into
  heading-based parts (`#p1`, `#p2`, …), each planned in turn. _(My call; the
  threshold is tunable.)_
- **Page bundles:** the source cap counts bundles. A Markdown page and the local
  images it links are one source (§5), so the screenshots of a manual do not
  count.

### Area wikis

A project with more sources than one wiki holds splits into flat area wikis, not
nested ones. Each area wiki is a normal wiki in the registry. Several hundred
sources make 3–8 of them, and agents read that list in one call.

- Make one wiki per platform, per large component and per project.
- Each description says what belongs in the wiki and what does not. The
  descriptions are the general index.
- Cross-cutting sources, such as a glossary, go into a shared "core" area wiki.
- Ingest routing is manual: `wiki ingest --wiki <area> <files…>`.
- Wikis are never nested: a parent wiki's lint, staging and post-check would see
  a child's files as changes outside the plan, and page links cannot cross
  wikis.

## 2. CLI surface (Typer, entry point `wiki`)

The daily loop is `wiki ingest`; everything else is occasional.

| Command                                                                                     | LLM?                  | What it does                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ------------------------------------------------------------------------------------------- | --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `wiki init [<path>] [--name N] [--profile software\|general] [--description D] [--dry-run]` | no                    | Without `path`, `--name` is required and the path is `<wikis_dir>/<name>` (see Registry). `--dry-run` prints the resolved path, name and host repo, runs every refusal check, and writes nothing. When `path` is not a wiki yet: creates the folder (plus `git init` and an initial commit, unless `path` is inside an existing git repo, where the files are left for the user to commit), writes `AGENTS.md`, `CLAUDE.md`, `wiki.toml`, the section skeleton and empty indexes, and runs lint (must pass). In every case it registers the wiki in the registry. Idempotent, so running it on an existing or cloned wiki just registers it.                                                                                            |
| `wiki ingest [PATH…] [--note TEXT] [--wiki W] [--yes]`                                      | yes                   | With no paths, processes `inbox/` plus anything new, changed or deleted under `raw/`. With paths, copies them into `raw/` first. `--note` saves the text as `raw/notes/<date>-<slug>.md` and ingests it (used for capturing decisions from coding sessions). One gate at the end; `--yes` auto-accepts when lint passes.                                                                                                                                                                                                                                                                                                                                                                                                                |
| `wiki search <query> [--wiki W …\|--all] [--status …] [--top N]`                            | no                    | BM25-lite ranked results (wiki, path, id, title, summary, status, last_verified). Used by agents. `--wiki` repeats: the chosen wikis share one ranking, and a wiki named twice is searched once.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `wiki status [--wiki W\|--all [--brief]]`                                                   | no                    | Usage against caps, stale pages, pending inbox items, quarantine, last 5 log entries. `--all --brief` reads only each `wiki.toml`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `wiki lint [--deep] [--fix] [--yes] [--strict] [--wiki W]`                                  | `--deep`/`--fix` only | Deterministic checks always run. `--deep` adds a sampled LLM semantic pass whose findings are warnings, and writes `.wiki/reports/lint-<date>.md`. `--fix` runs plan → edit on the page-contract findings, one job per page, on a `wiki/fix-<date>` branch with the same single gate; `--yes` accepts only a run whose lint passes. Findings no model may touch (secrets, injections, stale pages, sha mismatches, caps on sources, the log) are listed with a hint.                                                                                                                                                                                                                                                                    |
| `wiki consolidate [--wiki W] [--yes]`                                                       | yes                   | Relink pages that link to retired ones, merge duplicates (two live pages of one status outside to-be sections; one becomes a stub with `superseded_by`), split oversized pages (when the cap leaves room for one new page), and promote implemented to-be facts into as-is pages, in that order: Opus plan → edit per job, at most 10 jobs (3 promotes) a run, on a `wiki/consolidate-<date>` branch with the same single gate. Then retired (deprecated or superseded) pages that nothing kept links to are archived deterministically, by `git mv` to `<section>/_archive/`; the summary names each page that waits and what links it. Findings that got no job are listed with a hint. `--yes` accepts only a run whose lint passes. |
| `wiki skill install [--user\|--project DIR] [--pointer]`                                    | no                    | Installs the `wiki-lookup`, `wiki-update` and `wiki-create` skills (§7), by default to the user-level skills dir. `--pointer` also writes a marked block of ≤ 15 lines into `DIR/CLAUDE.md`. Idempotent; prints the installed version.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `wiki doctor`                                                                               | tiny probe            | Checks the `claude` version and flags, login, model ids, settings isolation (no user memory leaking in), and the optional tools (Docling, gitleaks, ripgrep).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |

- **Wiki admin (no LLM):**
  - `wiki move NEWPATH [--wiki W]` moves a wiki that is its own git repo, with
    its `.git`, to `NEWPATH`. The target must be missing or an empty dir. It
    updates the registry, with no log line and no commit. It refuses a wiki
    inside a host repo (use `git mv` there, then `wiki init NEWPATH`) and a wiki
    found through `LLM_WIKI_PATH`.
  - `wiki rename NEWNAME [--wiki W]` renames the wiki in `wiki.toml` and the
    registry; the default follows. It rewrites the old name in `AGENTS.md`,
    `overview.md`, `glossary.md` and the `index.md` header only where the text
    is still what `init` wrote, and warns elsewhere. It logs, and commits the
    touched files when the wiki is its own repo. The folder keeps its name.
  - `wiki describe TEXT [--wiki W]` sets the one-line description the same way:
    `wiki.toml`, then the init-written text in `AGENTS.md`, `overview.md` and
    the `index.md` header. It logs and commits like `rename`.
- **Wiki resolution order:** `--wiki` (a name or a path) → the current directory
  is inside a wiki → the registry default.
- **Registry:**
  - The registry is `$LLM_WIKI_HOME/wikis.toml`, defaulting to the platform
    user-config dir. It maps name → path and holds the default wiki.
  - `LLM_WIKI_PATH` (an os.pathsep-separated list of wiki dirs) adds wikis with
    no registration step. This suits setups where wikis are provisioned rather
    than created.
  - `wiki status --all` lists every known wiki with its path and cap usage.
    `wiki status --all --brief` lists only name, path and description. It reads
    each `wiki.toml` and nothing else, so it costs the same however many wikis
    there are, and the skill uses it.
  - `wikis_dir` in `$LLM_WIKI_HOME/config.toml` names the folder new wikis go in
    when `wiki init` gets no path. When it is unset, the folder is the one
    parent every registered wiki shares, if there is exactly one and it is not
    inside a git repo. Otherwise `wiki init` without a path refuses: pass a path
    or set `wikis_dir`.

## 3. Wiki layout (its own git repo, or a folder inside an existing repo)

```text
<wiki>/
├── AGENTS.md          schema + rules (rendered from template at init; tool-agnostic)
├── CLAUDE.md          "@AGENTS.md"
├── wiki.toml          name, description (one line: what belongs here), profile, sections, cap overrides (≤ hard max), models
├── inbox/             drop zone (gitignored contents are NOT ignored: inbox is empty after ingest)
├── raw/               IMMUTABLE evidence; ingest moves inbox files to raw/<section-hint>/<slug>.<ext>; raw/notes/ for --note
├── wiki/
│   ├── index.md  log.md  overview.md  glossary.md  open-questions.md
│   ├── <section>/_index.md + pages
│   └── sources/src-<slug>.md      one summary page per raw source
└── .wiki/
    ├── manifest.json            committed; one entry per raw source (path, sha256, size, mime, converter, converted[], pages_touched[], status, flags, first_seen, last_ingested, members[]: the page's linked images, each with path and sha256)
    ├── converted/<sha>.md (+ .csv/.profile.md/.notes.md)   committed cache
    ├── quarantine/              flagged sources (gitignored), with a reason file
    ├── reports/                 lint reports
    └── runs/<run-id>/           plan.json, transcripts, validation results (gitignored)
```

A page's linked images live next to it, as `raw/<page path>/<image>`. They are
evidence, not sources: they have no manifest entry of their own. `members` is
absent on entries older than bundles; such a page is not reported as changed
until its own file changes.

**Profiles** set the default sections. _(My call: two profiles.)_

- `software`: `architecture/`, `components/`, `conventions/` (coding, git, PR,
  review, DoD), `decisions/` (ADR-NNNN), `requirements/` (to-be only),
  `operations/` (environments, runbooks), `concepts/`, `sources/`.
- `general`: `concepts/`, `topics/`, `howto/`, `references/`, `proposals/`
  (to-be only), `sources/`.

## 4. Page contract (enforced by lint)

Frontmatter (closed vocabularies):

```yaml
id: conventions.git-flow        # stable dot-path, never reused; filename = last segment
title: …
type: concept|component|system|integration|environment|process|convention|decision|requirement|howto|reference|glossary|source-summary|overview|hub
status: as-is|to-be|deprecated|superseded     # to-be pages live only in the profile's to-be sections (requirements/, proposals/) or decisions/ with adr_status: proposed
adr_status: proposed|accepted|rejected|superseded   # decisions/ only
summary: "1–2 sentences; this IS the index entry"
sources: [{path: raw/…, sha256: …, locator: "§2 / slide 4 / Sheet1!A1:D20"}]
confidence: stated|high|medium|low
review_status: draft|reviewed
last_verified: YYYY-MM-DD
review_after: YYYY-MM-DD        # +90d default, +60d for conventions/operations
supersedes: []  superseded_by: null  related: []  tags: []
```

- **Body:** H1 → **TL;DR** (2–4 lines) → "Rules for agents" (convention/process
  pages only: imperative, testable) → sections → "Contradictions / open points"
  → "Related" → footnotes `[^n]: raw/… — locator`.
- Every claim carries a footnote that points to `raw/` only. Uncited claims sit
  inside `> [!unverified]`.
- A raw path with spaces goes in angle brackets: `[^n]: <raw/a b.md> — locator`.
  Files placed straight in `raw/` keep their names, so these paths occur. Lint
  also reads backticks and percent-encoding.
- **Contradictions:** never overwrite. Keep both claims with citations, lower
  the confidence and add an entry to `open-questions.md`. When the contradiction
  is resolved, strike the losing claim through with "superseded by … on date".
- Ingest may create `review_status: draft` pages. Pages marked `reviewed` change
  only through the gate, and the diff summary highlights such changes.

## 5. `wiki ingest` flow (approach C)

1. **Preflight:** clean git tree on `main`, wiki resolved, `claude` available.
2. **Scan** (`manifest.py`): classify every source as new, changed, unchanged or
   deleted. A no-op ingest exits 0 with "nothing to do".
3. **Convert** (`convert.py`):
   - `.md`/`.txt`: copied as-is.
   - Supported formats are exactly: md/txt (including notes), JSON/YAML,
     Mermaid, images (SVG included), pptx, xlsx, csv, docx and PDF.
   - `.json`/`.yaml`/`.yml` (`structured.py`): the raw text in one fenced code
     block. Over `split_chars`, one `##` section per top-level key: JSON values
     re-indented, YAML raw with its comments. A section still over the limit is
     hard-cut. A file that does not parse is converted as text and flagged
     `invalid-structure`. YAML custom tags (`!Ref`) count as valid.
   - docx, pptx, xlsx, csv: MarkItDown; for pptx, python-pptx also extracts the
     speaker notes.
   - xlsx sheets over 200×30: CSV plus a profile instead of inline tables. Every
     inline or preview table leads with a `(row)` column (the sheet row number)
     under a `range:` line, so a locator can name a cell range; cells are
     clipped at 1,000 characters.
   - PDF: MarkItDown first. If the text layer is thin (< 200 chars/page),
     escalate to Docling when installed; otherwise flag it "needs-vision".
   - Images: no conversion; they are sent to the plan call as image blocks
     (stream-json stdin; the plan call stays tool-less), and the resulting facts
     are `confidence: low`.
   - `.mmd`/`.mermaid`: the raw text in one ` ```mermaid ` fence. Over the part
     limit, `## lines N–M` sections cut at line breaks, each in its own fence.
   - `.svg` (`svg.py`): an image. cairosvg draws it as a PNG for triage and
     vision; its URL fetcher refuses everything but `data:`, so an SVG never
     reads a local file or the network. Its converted text also lists the labels
     (`<title>`, `<desc>`, `<text>`, `<foreignObject>`), because cairosvg does
     not draw `<foreignObject>`, where Mermaid and draw.io put their labels. A
     page's linked SVGs are members like any image, without the label list.
   - **Page bundles:** a Markdown source and the local images it links
     (`![…](rel/path.png)` or `[…](rel/path.png)`) are one source. See "Page
     bundles" below.
   - Unknown types fail loudly.
4. **Screen** (`screen.py`), on the converted text:
   - **Secrets:** the regex set (from kbpipe `secrets.py`, extended) plus
     gitleaks if it is on PATH. Values are redacted in the converted text (key
     name kept, value replaced with `‹REDACTED:type›`). The raw original is kept
     in `raw/` but is the only place a secret can remain, and an optional strict
     mode in `wiki.toml` quarantines instead. Redaction counts appear in the
     gate summary.
   - **Injection heuristics:** text addressing an AI, assistant or agent;
     "ignore previous"-style overrides; requests to run tools or change agent
     config; direction-mark or Unicode-tag characters, or a run of four or more
     zero-width ones (single zero-width spaces, common in exports, are stripped
     before the rules run instead); large base64 blobs of at least four distinct
     characters. A hit moves the source to quarantine with a reason file, and
     the rest of the batch continues. `wiki ingest --trust <file>` releases it
     and records `flags: [trusted]` in the manifest.
5. **Branch:** `wiki/ingest-<yyyymmdd>-<slug>`.
6. **For each source, sequentially:**
   - a. **Plan call** (`claude -p`, `--tools ""`, `--json-schema plan.v1`). It
     receives the system prompt (`AGENTS.md` plus the plan instructions), the
     section indexes, the candidate pages (top hits from `search.py` on the
     source's terms, ≤ 8 pages including their TL;DR and full text), and the
     converted source wrapped as untrusted data. The plan lists the pages to
     create or update: id, section, type, status, the claims with locators,
     contradictions found, open questions, and the summary update for
     `src-<slug>`.
   - b. **Validate the plan** (Python): ≤ 15 pages; caps (no new pages at cap);
     ids follow the grammar; as-is/to-be routing matches section and status;
     every locator cites this source or an existing raw path; no edits planned
     to `AGENTS.md`, `CLAUDE.md`, `.claude/` or `raw/`; a whole new source plans
     at least one page, or says why not in its open questions. One retry with
     the errors appended, then the source fails open (reported, skipped). A
     rejected plan's errors are kept in the run dir
     (`<n>-<slug>.plan.errors.json`).
   - c. **Edit session** (`claude -p`, `--tools Read,Edit,Write,Glob,Grep`, cwd
     = wiki, no Bash, no Web, `--permission-mode acceptEdits` or the equivalent
     verified by `doctor`). It receives the validated plan plus the rules, and
     edits pages in place.
   - d. **Post-check:** changed files must be a subset of the planned files plus
     `src-` and `open-questions.md`; anything else is reverted and reported.
     Then frontmatter and citations are validated; any failure gets one repair
     retry, and the lint errors it was given are kept in the run dir
     (`<slug>.repair.findings.json`).
7. **Finalize (deterministic):** `index.py` rebuilds every `_index.md` and
   `index.md`; `lint.py --changed` must pass; the manifest is recorded
   (pages_touched, sha); one parseable entry `## [YYYY-MM-DD] ingest | <title>`
   per source is appended to `log.md`; inbox files are moved into `raw/`;
   commit.
8. **Gate:** prints a diff summary (pages created, updated or reviewed-touched;
   contradictions; unverified and low-confidence claims; quarantined and failed
   sources; cost from the result JSON).
   - `accept` fast-forwards `main` and deletes the branch.
   - `reject` deletes the branch and puts inbox files back.
   - `diff` opens `git diff main…branch` and then re-asks.
   - Nothing is ever pushed.
9. **Changed or deleted sources** use the same flow. Sources are keyed by `raw/`
   path. An inbox file whose name matches an existing raw source (or an explicit
   `wiki ingest --replace raw/<path> <newfile>`) replaces it, with
   `supersedes_sha` recorded. A file removed from `raw/` counts as deleted. The
   plan input also includes `manifest.pages_for(path)` and an old-vs-new
   conversion diff, and the plan may only modify claims that cite that source.
   For a deleted source, its claims become `[!unverified]` and an open-questions
   entry is added; nothing is deleted silently.

### Page bundles

- **Finding members:** a link counts when it is relative, names an image type
  and resolves to a file inside the ingested tree: the folder given, the file's
  own folder for a single file, `inbox/`, or `raw/`. The forms are
  `![alt](path)`, `![alt][label]` with its definition, `![label]`,
  `<img src="path">` and `![[path]]`. Plain links count too, `[text](path)` and
  `[text][label]` with its definition, wherever they sit in the page: a wiki or
  Confluence export lists a page's attachments that way. URL-encoded names and
  `?query` or `#fragment` suffixes are decoded. Links in code are ignored.
  Remote URLs, missing files and other types are ignored and listed in the run
  report. A plain link is only reported when it names an image type and its file
  is missing: links to other pages and to websites are normal text.
- **Placing members:** each goes to `raw/<page path>/<slugged file name>`. Links
  of one page that share a file name each get their folder's name in front. An
  embed's name depends only on the other embeds, so a plain link never renames
  one: the plain link gets its folder's name instead. The path depends only on
  the page's path and text, never on link order, so a raw page finds its members
  again in any later run. A page dropped directly in `raw/` keeps its images
  where its links point, as long as they stay inside `raw/`.
- **No double count:** a file both linked and dropped alone is a member only. An
  image linked by two pages is a member of both, with one copy each. An image
  already ingested as its own source stays one until the user deletes it, and is
  also a member.
- **Changed bundles:** a bundle is changed when the page or any member changes,
  appears or goes away. A member can be replaced in `raw/`, by dropping the file
  into `inbox/` at its raw path, or by ingesting the page's folder again. An
  image no page links any more is removed from `raw/`; git keeps it.
- **Plan call:** the part's text plus its images as image blocks, in link order,
  with the images' names listed in the prompt. `images.triage` drops tiny or
  unreadable images (listed in the report; they stay members), and each
  near-duplicate within the bundle is sent once. Every image is sent with the
  first part that links it.
- **Parts:** a bundle with more than `max_images_per_part` images to send splits
  into parts, like the 80k split: each holds a run of headings and the images
  linked in it, and falls back to paragraphs and lines when one heading holds
  too many.
- **Citations:** the page is the source and the image is in the locator:
  `[^n]: raw/user-manual.md — §Login, image login-screen.png`. The name in the
  locator must be one attached to that plan call, and such a fact is
  `confidence: low`.
- **Failures:** a quarantined bundle leaves `raw/` whole, with its images in
  `.wiki/quarantine/<page>.members/`, and `--trust` brings them back. A changed
  bundle that fails gets its last ingested page and images back, and its new
  files go to `inbox/`, in the page's folder. A member that is also a source is
  left to its own turn. A deleted page takes the images only it links with it.

## 6. Claude runner (`claude.py`, the only place CLI flags exist)

Based on kbpipe `llm/runner.py` (`build_argv`, `child_env`, `classify`, retries,
usage parsing):

```sh
claude -p --output-format json --model M --system-prompt-file <compiled> --tools <list> --no-session-persistence --setting-sources "" --strict-mcp-config --permission-prompts none --max-budget-usd <cap> [--json-schema S] [--permission-mode acceptEdits --restricted]
```

(the last group only for edit sessions; `--permission-prompts none` denies
instead of hanging; `--restricted` confines edits to the cwd).

- The prompt goes in on stdin. The plan call's cwd is an empty directory; the
  edit session's cwd is the wiki.
- A call with images uses the stream-json variant. `--output-format json`
  becomes `--output-format stream-json --verbose`, `--input-format stream-json`
  follows it, and everything else is unchanged. stdin is then one JSON line,
  `{"type":"user","message":{"role":"user","content":[{"type":"text",...}, {"type":"image","source":{"type":"base64","media_type":...,"data":...}}]}}`.
  The runner reduces the stdout stream to its last `type:"result"` line (none
  counts as a transient failure) and parses it as usual. Each image is first
  downscaled to a long side of at most 1568 px and re-encoded as PNG, or as JPEG
  (quality 85) when the PNG would exceed 3.75 MB. The copies live in a per-call
  temp dir, outside the call's cwd, and are deleted afterwards. `wiki doctor`'s
  `vision` probe checks that a random word drawn in a PNG comes back from a plan
  call.
- The child env strips API-key variables and disables auto memory
  (`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`). `--bare` is never passed.
- Error handling: transient errors get 3 jittered retries; usage limits pause
  with a clear message; auth failures print "run `claude /login`"; schema
  failures get one retry with the error. Edit sessions are never retried
  automatically; ingest's post-check and rollback handle a failed edit. The
  reported cost is the sum over all attempts.
- `--system-prompt-file` is accepted but missing from `claude --help`, so
  `wiki doctor` does not look for it there. Instead, its model probe proves the
  flag works: the model must echo a token that appears only in the system prompt
  file.
- The system prompt is byte-stable (`AGENTS.md` first) so prompt caching works.
- Default models (`~/.config/llm-wiki/config.toml`, overridable per wiki):
  `claude-sonnet-5-5` for plan and edit, `claude-opus-5-5` for `consolidate` and
  `lint --deep`. _(My call.)_
- Per-call budget caps are configurable; the default is $1 for a plan call, $2
  for an edit call and $3 for a `deep` call.

## 7. Agent consumption (read side, zero LLM cost from the CLI)

- `wiki skill install` writes `wiki-lookup/SKILL.md`, rendered from a package
  template and stamped with the CLI version, to the user-level skills dir by
  default. Being global, it works in every repo with no per-repo wiring.
  - It is model-invoked, with a third-person what-and-when description (≤ 1,024
    chars). The description is the only always-loaded cost.
  - `allowed-tools: Read, Grep, Glob, Bash(wiki status *), Bash(wiki search *)`;
    `disallowed-tools: Write, Edit`.
  - Steps: `wiki status --all --brief --format json` (lists the known wikis and
    their one-line descriptions, which decide which wikis apply, at most 3) →
    read each picked wiki's `index.md` → the relevant `_index.md` → one with a
    `--wiki` per picked wiki → read ≤ 5 pages for the whole lookup, TL;DR first.
- The optional `--pointer` CLAUDE.md block (≤ 15 lines) is only for repos that
  should name a preferred wiki: "for this repo prefer wiki `<name>`; use
  wiki-lookup before planning changes, creating branches/commits/PRs or touching
  build/deploy config."
  - Answers label each fact [AS-IS] or [TO-BE] and give the page link, the raw
    footnote, the confidence and `last_verified`. Pages past `review_after` are
    flagged STALE. Each fact names its wiki; when two wikis disagree, the answer
    shows both facts and says they conflict. If the wiki lacks the answer, the
    skill says "not in wiki" and offers `wiki-update`.
- Two more skills capture what a Claude Code session learned (M13). Both are
  rendered and stamped like `wiki-lookup`, and installed with it.
  - `wiki-update` is model-invoked, so a chat can offer it, for example after a
    lookup turned up new findings or answered "not in wiki". It never runs
    unasked: before any paid call it shows its plan and waits for an explicit
    yes.
  - `wiki-create` is user-only (`disable-model-invocation: true`). Creating a
    wiki fixes its name, path, scope and profile, and too many wikis weaken the
    description-based routing of `wiki-lookup`.
  - Neither pre-approves `wiki ingest` or `wiki init` (other than
    `wiki init --dry-run`), so Claude Code's permission prompt is a second gate.
    The Write tool is pre-approved only under the skill's own temp folder:
    `Edit(//tmp/wiki-update/**)` or `Edit(//tmp/wiki-create/**)`. Claude Code
    applies `Edit(...)` path rules to the Write tool, so the rule lets the skill
    write its sources there and nowhere else.
  - The source: one Markdown file per target wiki, written to a temp dir as
    `session-<yyyy-mm-dd>-<topic-slug>.md`. It holds the title, date, repo and
    branch; facts labelled as-is or to-be; decisions with their reason;
    conventions, commands and gotchas; open questions; and evidence (file paths,
    commits, commands run). It leaves out secrets, small talk and unverified
    guesses, unless a guess is marked unverified. Each file uses one of the 100
    source slots, so a session with nothing lasting is not ingested.
  - `wiki-update` picks up to 3 wikis by description, honouring a `CLAUDE.md`
    pointer, and gives each only what is in its scope. Before asking, it checks
    `wiki status --wiki W --format json` and names any other pending inbox or
    raw item the ingest will take too.
  - The gate needs a terminal, so after the yes the skill runs
    `wiki ingest --wiki W --yes <file>`: it accepts only when lint passes and
    rolls back otherwise. The skill reports each commit; undo is a git revert.
  - When no wiki fits, `wiki-update` proposes a new one: a kebab-case name, a
    description that says what belongs and what does not, the profile, and the
    path from `wiki init --name N --dry-run`. On a yes it runs `wiki init` and
    then the ingest. `wiki-create` follows the same steps. The skills refuse a
    path inside a git repo: the new wiki's files would stay uncommitted there,
    so the ingest could not run. They ask for a folder outside any git repo.
- Agents never write a wiki without the user's explicit yes.

## 8. Lint (`lint.py`)

Deterministic checks:

- frontmatter schema and closed vocabularies; id/filename agreement; duplicate
  ids;
- titles that look like duplicates (rapidfuzz ≥ 90);
- broken relative links; orphans (excluding indexes); pages missing from
  `_index`;
- footnotes pointing outside `raw/`, or to missing raw files; sha mismatch with
  the manifest; a footnote definition glued to the text above it
  (`footnote-spacing`, warning);
- uncited paragraphs (heuristic warning);
- pages over 400 lines; caps (sources, pages, section size);
- `review_after` in the past (stale);
- as-is pages citing only to-be sources or under to-be sections, and the
  reverse;
- `superseded` pages without `superseded_by`;
- screen patterns on pages; `log.md` format; `index.md` over 100 lines.

`--deep` uses an LLM to sample pages for contradictions, stale claims, concepts
that are mentioned three or more times but have no page, and missing
cross-links.

- **Sampling:** one tool-less call. The overview and glossary always go in, then
  the other pages, least recently verified first, until about 120k chars. Pages
  with a secret or injection finding are never sent. The report's `deep:` line
  says how many pages were sampled out of how many.
- **Severity:** deep findings (`deep-contradiction`, `deep-stale-claim`,
  `deep-missing-page`, `deep-missing-link`) are always `warn`, so `--deep` keeps
  lint's exit codes.
- **Dropped findings:** a finding that names pages outside the sample, has the
  wrong number of pages for its kind, or carries injection text is dropped, and
  the report counts the drops. Messages are redacted before they are shown.
- **Flagged pages in maintenance:** a page with a secret or injection finding
  (error or warn) gets no `--fix` or `consolidate` job, and its text never
  enters a plan or deep prompt. A flagged `open-questions.md` is no allowed file
  of an edit. Edit sessions run in the wiki root with file tools; each edit call
  passes `--disallowed-tools` with a `Read(./<path>)` rule per flagged file and
  `Read(./.wiki/quarantine/**)`. The rules are relative to the wiki root, so its
  absolute path never enters one, and a `Read` deny also keeps the file out of
  Grep. Ingest edit sessions get the same rules for the pages flagged when the
  run starts; a file an edit may change is never denied, since it must be read
  to be edited. `wiki doctor` probes the denial (`read-denial`) with a canary
  file.

Exit codes: 0 ok, 1 findings, 2 error.

## 9. Reuse from kbpipe (`/tmp/edp-wiki-bulk-ingestion-pipeline/src/kbpipe/`)

Port and adapt these; do not import them, because kbpipe is Confluence-coupled.

- `llm/runner.py`: argv building, child env, error classification, retries,
  usage parsing. Drop the thread pool; ingest is sequential.
- `normalise/attachments.py` + `normalise/images.py`: the extractors and caps
  for the supported source formats. MarkItDown is the primary converter; these
  are the fallbacks and the condensers.
  - **images:** triage before any LLM sees them (drop tiny images and icons,
    sha256/pHash dedupe, per-source cap), then a vision description at
    `confidence: low`;
  - **pptx:** slide outline plus speaker notes (python-pptx);
  - **xlsx:** per-sheet tables, with CSV plus a profile for large sheets;
  - **csv:** the same small-vs-large handling as xlsx;
  - **docx:** text with its heading structure;
  - **PDFs:** the pypdf text layer as the first fallback, Docling when
    installed, and "needs-vision" pages rendered for the LLM when the text layer
    is thin.
- `normalise/secrets.py`: the redaction regexes and `never_ingest`.
- `stages/index.py`: index generation from frontmatter (re-shaped to the
  `_index.md` per section format).
- `stages/lint.py`: the check structure and the report writer.
- `kb-template/kb/AGENTS.md` §5–§8 and §11: the fact-preservation rules, the
  attachment-extraction table, the clean-up decision table and the
  update/coherence rules. This is strong content for the new `AGENTS.md`
  template.
- `tests/fake_claude/claude`: the scripted fake CLI for offline tests.

## 10. Repo layout (`/workspaces/llm-wiki`)

```text
pyproject.toml            py ≥3.12; package `llm-wiki`, script `wiki`; typer, pydantic v2, pyyaml, rapidfuzz, platformdirs, markitdown[all], python-pptx, openpyxl, pypdf, pillow, imagehash;
                          extras: docling; dev: pytest; version single-sourced; templates/prompts as package data (importlib.resources)
src/llm_wiki/
  cli.py config.py caps.py registry.py
  manifest.py convert.py screen.py
  claude.py schemas.py prompts/{plan,edit,lint_deep,consolidate}.md
  ingest.py gitops.py index.py lint.py search.py consolidate.py skill.py doctor.py
  templates/{AGENTS.md, CLAUDE.md, wiki.toml, profiles/*.toml, pages/*.md, skill-wiki-lookup.md, claude-pointer.md}
tests/ fake_claude/ fixtures/ (docx, pptx+notes, 2-sheet xlsx, thin pdf, png, fake-secret, injection, contradiction pair) test_*.py
docs/superpowers/specs/2026-10-26-llm-wiki-design.md   (this design, committed)
```

## 11. Milestones (each ends with tests green and a demo command)

1. **Deterministic core:** scaffold, config/registry, caps, `init`, manifest,
   convert, screen, index, lint, search, status. Demo:
   `wiki init demo && wiki status && wiki lint`.
2. **Runner + doctor:** fake claude; `wiki doctor` verifies the flags,
   `--permission-mode` and isolation against the real CLI (2.1.310 is installed
   here).
3. **Ingest:** plan → validate → edit → post-check → finalize → gate; changed
   and deleted sources; `--note`. _Done 2026-10-28: 621 offline tests; a real
   `wiki ingest --yes` of an AWS diagram, an annotated Jira screenshot and a
   docx produced an architecture page, a three-step howto in marker order and a
   conventions page, accepted with 0 lint errors for $0.39._
4. **Lookup skill + packaging:** `wiki skill install`; build the wheel and
   install it in a clean venv, where `wiki doctor` passes; run 5 evaluation
   questions from an unrelated repo. _Done 2026-10-28: the wheel installs in a
   fresh venv and `wiki doctor` passes there. From an unrelated repo, Claude
   Code with the skill answered 4 questions with [AS-IS] labels and raw
   citations, reading 1 page each, and said "not in wiki" for the fifth, for
   about $0.35 in total. A headless run needs `Skill(wiki-lookup)` allowed; an
   interactive one asks once._
5. **Maintenance:** `lint --deep/--fix`, `consolidate`, cap-reached behaviour.
   _Done 2026-10-29: 761 offline tests, among them a cap-reached end to end test
   (ingest refused at the cap, `consolidate` merges and archives, the retried
   ingest fits). On a copy of the M3 demo wiki seeded with a duplicate howto, an
   unlinked deprecated page, a built to-be requirement and a broken link, a real
   `lint --deep` sampled 11 of 11 pages and reported the to-be contradiction and
   the duplicate ($0.18). `consolidate` merged the duplicate (a superseded stub,
   its overview link retargeted, the stub archived), promoted the requirement
   (its open question removed), and archived the deprecated page, with 0 lint
   errors ($0.35). That run had no TTY, so its "interactive" gate ran through
   the `decide()` callback of `gate.decide`. `lint --fix --yes` removed the
   broken link ($0.10), and `wiki lint` then exited 0._
6. **Real use:** ingest 5–10 real sources one at a time; tune the prompts. _Done
   2026-10-30: 823 offline tests. Edit sessions now get deny-read rules
   (`read-denial` probe ok on the real CLI), a timed-out `claude` loses its
   whole process group, and lint warns on `footnote-spacing`. Ten real sources
   went in one per run: md, csv ×2 (one 15 MB), xlsx ×2, docx, pptx, png
   diagram, a 66-page text PDF, and a drawio file that intake refused as
   unsupported. The baseline cost $3.90 plus $0.60 for `lint --deep`: 0 lint
   errors, 1 plan retry, 2 repairs, 0 strays, 11 `uncited-paragraph` warns. Its
   14 defects, and 3 more found while tuning, led to code fixes (zero-width
   spaces and repeated-character runs no longer quarantine a source;
   `basic_auth` redacts only a value that decodes to `user:pass`; sheet tables
   carry row numbers and keep cells up to 1,000 characters; an empty plan for a
   new source is retried; plan errors and repair findings are kept in the run
   dir) and to two prompt rounds re-run from snapshots ($4.22): uncited open
   points, abbreviated identifiers, folded diagram flows, merged image locators
   and part-named source titles are gone. Total real spend $8.81 including both
   doctor runs. Left: images inside documents are not read, docx merged cells
   shift columns, and a new page links related existing pages in only some runs
   (older pages never gain the back-link; `lint --deep` reports it)._

7. **Page bundles:** a Markdown page and the local images it links are one
   source; a lookup covers up to 3 wikis (that part landed in #6). _Done
   2026-11-03: 919 offline tests. A real run ingested 3 real pages one per run,
   in a scratch wiki: an API page with no images ($0.34), an architecture page
   with 14 images ($0.45) and a manual page with 33 ($1.23, split into 2 parts).
   `wiki status` counted 3 sources for 50 raw files. Triage sent 42 images and
   held back 5 near-duplicates. Plans cited 18 images by name, and a checked
   screenshot matched its claims. 0 lint errors. One plan retry came from a
   high-confidence image fact. Total real spend $2.07 including `wiki doctor`,
   which passed. The run found the model mangling two image names (`-jpg` for
   `.jpg`), which the locator check then missed; both are fixed. Left: a page's
   `confidence` is one value, so image facts on a mixed page show its level, not
   `low`. Plans cite an image only when it adds a fact, so many screenshots
   leave no citation._

8. **Linked images:** a plain link to a local image, like
   `[login.png](attachments/login.png)`, counts as part of its page, so an
   export's attachment list no longer makes each image a source. A plain link to
   another type or to a website stays normal text and is not listed as ignored.
   _Done 2026-11-05: 949 offline tests. In a scratch wiki with the fake claude,
   a real export of 77 pages and 203 images counted 82 sources, down from 191.
   The real ingest is still open._

9. **Wiki admin:** `wiki move`, `wiki rename` and `wiki describe` change a
   wiki's path, name and description without hand edits. Changing the profile is
   out of scope: it would strand pages in dropped sections. _Done 2026-11-27:
   1004 offline tests. No real run: the commands make no LLM call, so the cost
   was $0._

10. **JSON and YAML sources:** `wiki ingest` takes `.json`, `.yaml` and `.yml`
    configs and specs (OpenAPI, k8s, CI, settings), cited by key path. Data
    exports as tables are out of scope. _Done 2026-12-02: 1029 offline tests. A
    real run in a scratch wiki ingested a small OpenAPI YAML ($0.18) and a JSON
    settings file ($0.07), one per run, with $0.25 total spend. Every claim
    cited a key path (`paths./orders/{id}/cancel.post`, `queue.max_retries`) and
    matched the source, and lint found 0 errors. The final review found that
    splitting could cut a secret across two parts, cut inside a code fence at a
    YAML comment, or leave a file just under the limit split without key
    sections; all three are fixed. Left: an empty `.json` is flagged
    `invalid-structure`; a split large JSON is re-serialised (`1.10` becomes
    `1.1`, and duplicate keys are lost); a large top-level YAML list gets no key
    sections._

11. **Mermaid and SVG sources:** `wiki ingest` takes `.mmd`/`.mermaid` diagram
    code and `.svg` diagrams, both diagrams-as-code exports and hand-drawn ones.
    An SVG is drawn as a PNG for vision and its labels go in the converted text.
    SVGs linked from a page become members. _Done 2026-12-03: 1059 offline
    tests. A real run in a scratch wiki spent $0.71 in total. `wiki doctor`
    passed with the new `svg` check ($0.05). The run ingested a `.mmd` flowchart
    ($0.19), a Mermaid-style SVG with `<foreignObject>` labels ($0.08), a
    hand-drawn SVG ($0.10) and a page that links an SVG ($0.13), one per run.
    Lint found 0 errors. The hand-drawn SVG's zone membership was read from the
    layout alone. The page cited its SVG as an image locator and flagged a real
    contradiction. The run found that the model counted Mermaid lines wrong (off
    by 2), so Mermaid locators are now a node id or an edge
    (`edge Client -> Gateway`); a re-run cited every edge exactly ($0.16). The
    final review found that the prompt let SVG facts be `high` while the
    validator forces `low`, and that labels ran words together across `<br/>`;
    both are fixed. Left: cairosvg crashes on a dangling reference (an undefined
    `marker-end`), so such an SVG is refused as unreadable; a page's linked SVGs
    get no label list; an image embedded in an SVG has no pixel cap of its own;
    a source an older version refused is retried only after its bytes change._

12. **Fast wiki listing:** `wiki status --all --brief` gives name, path and
    description from each `wiki.toml` alone, and the skill's first step uses it.
    PIL, imagehash, openpyxl and rapidfuzz are now imported where they are used,
    so no read command loads numpy. _Done 2026-12-04: 1063 offline tests. In a
    scratch home with 10 wikis holding 200 MB of ingested raw files,
    `status --all --format json` took 1.7–2.6 s before. After the change, the
    full form took 0.7 s and `--brief` 0.47 s. No real run: no LLM call changed,
    so the cost was $0._

13. **Session capture:** the `wiki-update` and `wiki-create` skills,
    `wikis_dir`, and `wiki init` without a path or with `--dry-run` (§2, §7).
    _Done 2026-12-12: 1108 offline tests. Two real runs in a scratch home with
    `claude -p`, each a plan turn and then a "yes" turn. Into an existing wiki:
    the plan showed the target, the source outline and 0 of 100 slots, and
    nothing ran before the yes; the ingest added a conventions page with 0 lint
    errors. With no fitting wiki: the skill proposed `platform-operations` under
    `wikis_dir`, dry-ran it, and after the yes ran init and the ingest (0 lint
    errors). The first try found that Claude Code ignores `Write(//tmp/…/**)` in
    a skill's `allowed-tools`; probes showed that `Edit(//tmp/…/**)` allows the
    Write tool inside the folder and denies it outside, even with
    `disallowed-tools: Edit`, so the skills use that. Total cost $1.22: $0.52
    and $0.55 for the two runs, $0.135 for the denied first try and $0.016 for
    the probes. Follow-up 2026-12-13: the create steps stop when the user gives
    no folder outside a git repo, and `wiki-update` says a new wiki stays empty
    when its ingest is denied or commits nothing (1110 offline tests)._

## 12. Verification

- **Offline `pytest` with the fake claude:**
  - argv and env (no `--bare`, no API key);
  - plan validation rejects over-cap, wrong routing, foreign citations and
    forbidden paths;
  - the post-check reverts unplanned files;
  - re-running an ingest with nothing changed is a no-op;
  - a changed source touches only `pages_for` pages; a deleted source marks
    claims unverified;
  - secret and injection fixtures are quarantined and never appear in `wiki/`,
    `.wiki/converted/` or git history;
  - the contradiction fixture records both claims plus an open question;
  - lint detects each seeded issue (broken link, orphan, stale, oversize,
    uncited, sha mismatch, duplicate title, superseded without successor, cap
    exceeded).
- **Real checks:**
  - `wiki doctor` passes;
  - ingest 3 fixtures into a demo wiki and accept;
  - `wiki lint` exits 0;
  - the wheel builds and installs in a fresh venv; `wiki init` on a cloned wiki
    only registers it; `LLM_WIKI_PATH` discovery works;
  - with the skill installed globally, Claude Code in any repo answers the
    evaluation questions with [AS-IS]/[TO-BE] labels and raw citations while
    reading ≤ 5 pages, and says "not in wiki" for an unanswerable question.

## After approval

1. Commit this design as `docs/superpowers/specs/2026-10-26-llm-wiki-design.md`
   on a feature branch.
2. Produce the detailed task-by-task implementation plan (writing-plans) for
   milestone 1, then implement test-first.

## Left to the builder

Exact BM25 parameters; prompt wording; the order of the injection-heuristic
regexes; the converter thresholds within the stated rules; the Typer UX details
(colors, progress); the `wiki.toml` key names.
