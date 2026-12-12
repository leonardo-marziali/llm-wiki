---
name: wiki-create
description:
  Creates a new llm-wiki wiki and seeds it with what this Claude Code session
  learned. Proposes a name, a scope description, a profile and a path, then runs
  `wiki init` and the first ingest after an explicit yes. Use only when the user
  runs it.
disable-model-invocation: true
allowed-tools:
  Read Grep Glob Edit(//tmp/wiki-create/**) Bash(wiki status *) Bash(wiki search
  *) Bash(wiki init --dry-run *)
disallowed-tools: Edit
metadata:
  llm-wiki-version: "{version}"
---

# Wiki create

Create a new wiki for what this session learned, and ingest one Markdown source
into it. `wiki init` fixes the wiki's name, path, scope and profile. The ingest
is a paid `claude -p` run that commits to the wiki. Run neither before the
user's explicit yes to your plan.

## Steps

1. Decide what this session learned that will still hold next month. If nothing
   lasting was learned, say "nothing worth capturing" and stop.
2. Run `wiki status --all --brief --format json`. If an existing wiki's
   description already fits, say so and suggest the `wiki-update` skill. Go on
   only if the user still wants a new wiki.
3. Write the source with the Write tool, as described in "The source" below.
   Name it `session-<yyyy-mm-dd>-<topic-slug>.md`. Put it in
   `/tmp/wiki-create/`. The Write tool is pre-approved only there. Never write
   inside a wiki. Claude Code applies `Edit(...)` path rules to the Write tool,
   so the rule lets the skill write its sources there and nowhere else.
4. Plan the new wiki with the steps in "New wiki" below.
5. Show the plan, then ask whether to run it. The plan lists:
   - the new wiki: name, description, profile and path;
   - the source file and a short outline of it;
   - that the ingest is a paid run of a few minutes, and commits to the wiki;
   - that the source stays in the wiki's `raw/` and uses one of its source
     slots.
6. Wait for an explicit yes. Anything else is a no. A yes covers only the plan
   you showed: if the plan changes, show it again and ask again.
7. Create the wiki: run the `wiki init` command from the dry run, without
   `--dry-run`.
8. Run `wiki ingest --wiki <name> --yes "<file>"` as its own Bash call, with a
   10-minute timeout (600000 ms). It is not pre-approved, so the user sees a
   permission prompt. If the user denies it, say: "The new wiki exists and is
   empty." Give the command to run later, `wiki ingest --wiki <name> "<file>"`,
   then stop.
9. Report the outcome. Relay the ingest's summary lines: the per-source status,
   the `created:` and `updated:` pages, and any `!` line (a reviewed page was
   touched; the user should check it). Then:
   - `accepted: … merged into …` means the ingest is committed in the wiki. Say
     so, and say that undo is a `git revert` of that commit in the wiki.
   - Exit code 1 with `rejected: lint found …` means lint failed and the run
     rolled back. The new wiki stays, empty. Say where the source file is. The
     user can run `wiki ingest --wiki <name> "<file>"` in a terminal to review
     it at the gate.
   - `nothing to do` means the ingest found no work. If a
     `refused: … exceed the cap` line came first, the source was moved to the
     wiki's `inbox/`. The new wiki stays, empty.
   - Any other failure: show the error.

Never retry a failed command on your own. Run each `wiki` command as its own
Bash call, with no `;`, `&&` or pipes: only such calls match the permission
rules.

## The source

{session_source}

## New wiki

{create_steps}
