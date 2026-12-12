# llm-wiki

[![PyPI](https://img.shields.io/pypi/v/llm-wiki-tool)](https://pypi.org/p/llm-wiki-tool)
[![Python](https://img.shields.io/pypi/pyversions/llm-wiki-tool)](https://pypi.org/p/llm-wiki-tool)

`wiki` keeps small, capped, LLM-maintained wikis that coding agents read. You
drop source files (documents, slides, sheets, PDFs, images, Mermaid and SVG
diagrams, notes) into a wiki; `wiki ingest` has headless Claude Code plan and
write cited pages on a branch, and you accept or reject the result at one gate.
Agents read the wiki through the read-only `wiki-lookup` skill, at no LLM cost.

## Requirements

- Python 3.12 or later
- git. If `user.name` and `user.email` are not set, `wiki init` asks for them on
  a terminal and saves them in the new repo only
- [Claude Code](https://code.claude.com) logged in with a subscription
  (`claude /login`); `wiki` never uses an API key
- The system library libcairo, to ingest `.svg` files; `wiki doctor` checks it.
  Mermaid files (`.mmd`, `.mermaid`) need nothing extra

## Install

```sh
pipx install llm-wiki-tool      # or: pipx install 'llm-wiki-tool[docling]'
wiki doctor                     # checks claude, its flags, login, isolation and image input
```

The package is `llm-wiki-tool` on PyPI; the command it installs is `wiki`.
Releases and their notes are in [CHANGELOG.md](CHANGELOG.md).

## Quick start

```sh
wiki init ~/wikis/payments --description "Payments team conventions and architecture"
cp design.docx diagram.png ~/wikis/payments/inbox/
wiki ingest --wiki payments     # plan, write on a branch, then accept or reject
wiki search "refund flow" --wiki payments
wiki status --all
wiki skill install              # the wiki-lookup, wiki-update and wiki-create skills, for every repo
```

A wiki is either its own git repo or a folder inside an existing repo. Wikis are
found through `--wiki NAME|PATH`, the current directory, the registry
(`$LLM_WIKI_HOME/wikis.toml`, written by `wiki init`) or `LLM_WIKI_PATH`, a list
of wiki directories separated by the platform path separator. Running
`wiki init` on an existing or cloned wiki only registers it.

Claude Code asks once before it runs `wiki-lookup`. Once you approve, the
skill's own `allowed-tools` cover `wiki status`, `wiki search` and reading
pages. The skill lists the wikis with `wiki status --all --brief`, which reads
only each `wiki.toml`, so it stays fast however many wikis you have. A skill
installed by an older version runs the full `status --all`; run
`wiki skill install` again to refresh it. To skip the prompt, for example in
headless `claude -p` runs, add `"Skill(wiki-lookup)"` to `permissions.allow` in
your Claude Code settings.

To make one repo prefer a wiki, run
`wiki skill install --project <repo> --pointer --wiki <name>`. It writes a short
marked block into `<repo>/CLAUDE.md`.

## Commands

| Command              | What it does                                                      |
| -------------------- | ----------------------------------------------------------------- |
| `wiki init`          | Create or register a wiki; PATH is optional, `--dry-run` checks   |
| `wiki ingest`        | Ingest the inbox, paths or `--note` text, then one gate           |
| `wiki search`        | Ranked page search for agents (`--format json`, repeat `--wiki`)  |
| `wiki status`        | Usage against caps, stale pages, pending and quarantined          |
| `wiki status --all`  | Every known wiki; `--brief`: only name, path, description         |
| `wiki lint`          | Deterministic checks of pages, links, citations and caps          |
| `wiki lint --deep`   | Also a sampled LLM pass; writes `.wiki/reports/lint-<date>.md`    |
| `wiki lint --fix`    | Repair the findings on a branch, then one gate (`--yes`)          |
| `wiki consolidate`   | Split, merge, promote and archive pages, then one gate (`--yes`)  |
| `wiki describe`      | Set the one-line description and commit                           |
| `wiki rename`        | Rename the wiki and its registry entry, and commit                |
| `wiki move`          | Move a wiki that is its own repo and update the registry          |
| `wiki skill install` | Install the `wiki-lookup`, `wiki-update` and `wiki-create` skills |
| `wiki doctor`        | Check `claude`, its flags, login, isolation and read denial       |

## Renaming, moving and describing a wiki

- `wiki describe "TEXT"` sets the description in `wiki.toml`.
- `wiki rename NEWNAME` sets the name in `wiki.toml` and the registry. The
  default wiki follows the rename. The folder keeps its name.
- Both also rewrite the text `wiki init` wrote in `AGENTS.md`,
  `wiki/overview.md`, `wiki/glossary.md` and the `wiki/index.md` header. Text
  that was edited since is left alone, with a warning.
- Both follow the git rules of `wiki ingest`: no leftover `wiki/*` branch,
  `main` in a wiki's own repo, and no uncommitted changes outside `inbox/` and
  `raw/`. They add a log line and commit only the files they touched. A wiki
  inside another repo is left for you to commit. If a step fails, the files go
  back to how they were.
- After a rename, run `wiki skill install --project DIR --pointer` in each
  project whose `CLAUDE.md` points at the old name.
- `wiki move NEWPATH` moves a wiki that is its own git repo, with its `.git`.
  `NEWPATH` must be missing or an empty directory.
- `wiki move` refuses:
  - a wiki inside another repo: use `git mv` there, then `wiki init NEWPATH`;
  - a wiki found through `LLM_WIKI_PATH`: move it and update the variable.
- A wiki's profile cannot be changed after `wiki init`.

## Caps and consolidate

Every wiki has hard caps (500 pages, 100 per section, 100 sources); `wiki.toml`
may only lower them, under `[caps]`, and each `warn_*` level defaults to 80% of
its `max_*`. Near a cap, `wiki status` prints a `near cap:` line. At the page
cap, ingest still updates existing pages but refuses new ones: the source is
kept in `raw/` as failed, and the message ends with "run `wiki consolidate` or
start a new wiki". `wiki consolidate` then frees room on a branch, behind the
same gate: it retargets links to retired pages, merges duplicate titles (one
page becomes a `superseded` stub; a to-be twin of an as-is page or a retired
page is left to you), splits pages over 400 lines while the cap leaves room for
one new page, and promotes to-be pages whose fact is now built (at most 3 a
run). Retired pages that nothing links to any more move to
`<section>/_archive/`, and their ids are never reused for topic pages (a source
page's id follows its raw path, so a raw file re-added at the same path gets its
`src-…` id back); the summary names each retired page that still waits and the
files that link it. At the source cap, ingest refuses new sources instead: start
a new wiki or delete obsolete raw sources. Maintenance never adds evidence or
refreshes `last_verified`; stale pages and changed sources stay yours to
re-check. The next `wiki ingest` retries the failed source.

A page with a secret or injection finding gets no maintenance job, and its text
never enters a plan or `--deep` prompt; when `wiki/open-questions.md` has such a
finding, no edit may change it. Edit sessions work in the wiki root with file
tools; `claude` denies them reading the flagged files and `.wiki/quarantine/`
(`Read(./…)` rules passed with `--disallowed-tools`, which also keep those files
out of Grep), and `wiki doctor` probes that the denial holds (`read-denial`).

## Capturing a session

`wiki skill install` also installs two skills that turn what a Claude Code
session learned into a wiki source.

- `wiki-update` captures the session into the wikis whose descriptions fit, at
  most 3. If nothing fits, it plans a new wiki. Claude can offer it, for example
  after `wiki-lookup` answers "not in wiki". You can also run it yourself.
- `wiki-create` makes a new wiki and seeds it. Only you can run it, as
  `/wiki-create`.

Both skills work the same way:

- They write one Markdown source per wiki to `/tmp/wiki-update/` or
  `/tmp/wiki-create/`, never into a wiki. The Write tool is pre-approved only
  there. Claude Code applies `Edit(...)` path rules to the Write tool, so the
  rule lets the skill write its sources there and nowhere else.
- They show a plan: the wikis, the sources, and the paid ingest. Nothing that
  writes a wiki runs before your explicit yes.
- Claude Code then asks for permission to run `wiki ingest` and `wiki init`.
  Neither is pre-approved. `wiki status`, `wiki search` and
  `wiki init --dry-run` are.
- They refuse to create a wiki inside a git repo, such as your project: the new
  wiki's files would stay uncommitted there, so the ingest could not run. They
  ask for a folder outside any git repo.
- The ingest runs with `--yes`. The skill reports the outcome and the ingest's
  summary. To undo an accepted ingest, run `git revert` on its commit in the
  wiki.
- Each capture adds one source to the wiki's `raw/`, so it uses one of the 100
  source slots.

To skip the prompt that loads `wiki-update`, add `"Skill(wiki-update)"` to
`permissions.allow` in your Claude Code settings. It skips only that prompt:
`wiki ingest` and `wiki init` still ask.

New wikis go under `wikis_dir`, a setting in `$LLM_WIKI_HOME/config.toml`:

```toml
wikis_dir = "/home/me/wikis"
```

Without it, the folder is the parent that every registered wiki shares, unless
that parent is inside a git repo. If the wikis have different parents, or the
parent is inside a git repo, `wiki init` asks you to pass a path or set
`wikis_dir`. With the folder known, `wiki init --name payments` creates
`<wikis_dir>/payments`, and `--dry-run` checks everything and writes nothing.

## Pages with images

A Markdown file and the local images it links are one source, so the screenshots
of a manual do not count against the source cap.

```sh
wiki ingest --wiki payments ./payments-docs # a folder of pages and attachments
```

- Links count when they are relative, like `![login](attachments/login.png)`,
  and stay inside what you ingest: the folder, or a single file's own folder.
  Reference links, `<img src="…">` and `![[…]]` count too. A plain link to an
  image, like `[login.png](attachments/login.png)`, counts as well, so an
  export's attachment list stays with its page. Plain links to pages and
  websites are ordinary text and are not listed. Remote embedded images and
  missing files are listed in the run report and otherwise ignored.
- Images go next to their page: `raw/user-manual.md` keeps its images in
  `raw/user-manual/`. An image two pages link is copied to both.
- One plan call gets the page text and its images in link order. Tiny images are
  dropped, and near-duplicates are sent once. Above 20 images to send
  (`max_images_per_part`, which `wiki.toml` may lower), the page is planned in
  parts, each with a run of headings and the images linked in it.
- Citations name the page and then the image:
  `raw/user-manual.md — §Login, image login-screen.png`. Facts read from an
  image are `confidence: low`.
- A page changes when any of its images changes. Replace the file in
  `raw/user-manual/`, drop it at `inbox/user-manual/login-screen.png`, or ingest
  the folder again. An image no page links any more leaves `raw/`.
- A quarantined page takes its images to `.wiki/quarantine/<page>.members/`, and
  `--trust` brings them back. A deleted page takes the images only it links.
- Wikis made before this keep their images as separate sources until you delete
  them, and nothing is ingested again until a page really changes.

## Splitting a large project

One wiki holds 100 sources. For a larger project, make one wiki per platform,
large component or project, side by side under one parent folder. Do not nest
them.

```sh
wiki init ~/wikis/core --description "Glossary and cross-team rules. Not team designs."
wiki init ~/wikis/billing --description "Billing and refunds. Not card processing."
wiki init ~/wikis/cards --description "Card processing. Not billing or refunds."
wiki ingest --wiki billing invoices.docx
wiki search "refund flow" --wiki billing --wiki cards
```

- Say what belongs and what does not in each description. The `wiki-lookup`
  skill reads the descriptions, picks up to 3 wikis and searches them together.
- `wiki search` ranks the chosen wikis in one list, and each hit names its wiki.
- A source lands in one wiki. Put cross-cutting sources in a "core" wiki, or
  ingest them into two wikis on purpose.
- You choose the wiki for each ingest.
- When two wikis share a host git repo, ingest into one at a time: each ingest
  switches the host repo's branch.

## Upgrading existing wikis

`wiki init` writes a wiki's `AGENTS.md` (its rules for the model) once, and the
tool never rewrites it. Wikis created by an older version keep their old rules.
To pick up new rules, compare your `AGENTS.md` with the packaged template
(`llm_wiki/templates/AGENTS.md` in the installed package) and copy the changes
by hand, keeping your wiki's own name, description and sections table.

Wikis created before `wiki lint --deep` existed lack `.wiki/reports/` in their
`.gitignore`. Add that line so the deep reports stay out of git; the commands
work either way.

Wikis created before 0.1.1 also lack `.DS_Store`, `Thumbs.db` and `desktop.ini`
in their `.gitignore`. Once Finder or Explorer drops one of these files outside
`inbox/` and `raw/`, `wiki ingest` refuses to start ("the wiki has uncommitted
changes"). Add the three lines and commit `.gitignore`.

Plain links to local images now count as part of their page. After upgrading:

- A page whose plain image links point at files already in `raw/` runs once more
  on the next `wiki ingest`, even when nothing was edited. This costs about as
  much as ingesting the page again: pages have cost $0.34–1.23 each in real
  runs. Pages last ingested before 0.3.0 do not run until they change.
- An upgraded wiki keeps its older images as separate sources, so a wiki at the
  cap stays there. To get below it, ingest the source folder again first, then
  delete the old image sources. Deleting first loses the picture from the page.
- A link can show as `missing:` when its image sits in `raw/` as its own source
  under a slugged name. Ingesting the folder again resolves it.

SVG and Mermaid files are now sources. After upgrading:

- A page that links an SVG already in `raw/` runs once more on the next
  `wiki ingest`, even when nothing was edited. This is a one-time paid re-run,
  like the one for image links above.
- An older version refused `.svg`, `.mmd` and `.mermaid` files. They are not
  retried by themselves, and dropping the same file into `inbox/` again leaves
  it there ("refused before"). To retry one, change its bytes (add a blank line
  at the end), then drop it into `inbox/` or save it over its copy in `raw/`.
  The next `wiki ingest` takes it.
