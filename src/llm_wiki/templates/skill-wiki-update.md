---
name: wiki-update
description:
  Captures what this Claude Code session learned (facts, decisions, conventions,
  commands, open questions) as a Markdown source and ingests it into the user's
  llm-wiki wikis, after showing a plan and getting an explicit yes. Use when the
  user asks to save, capture, record or update the wiki with what the session
  learned, or accepts an offer to do so, for example after a wiki lookup
  answered "not in wiki" or the chat found new verified facts. Never runs
  unasked.
allowed-tools:
  Read Grep Glob Edit(//tmp/wiki-update/**) Bash(wiki status *) Bash(wiki search
  *) Bash(wiki init --dry-run *)
disallowed-tools: Edit
metadata:
  llm-wiki-version: "{version}"
---

# Wiki update

Turn what this session learned into one Markdown source per target wiki, then
ingest it. Each ingest is a paid `claude -p` run that commits to the wiki. Run
nothing that writes a wiki before the user's explicit yes to your plan.

## Steps

1. Decide what this session learned that will still hold next month. If nothing
   lasting was learned, say "nothing worth capturing" and stop.
2. Run `wiki status --all --brief --format json`. Each row has the wiki `name`,
   `path` and `description`. Pick the wikis whose description fits what was
   learned, at most 3. When the repo's `CLAUDE.md` names a preferred wiki, pick
   that one first, and add another only for content outside its description.
3. For each picked wiki, write one source with the Write tool, as described in
   "The source" below. Name it `session-<yyyy-mm-dd>-<topic-slug>.md`. Put it in
   `/tmp/wiki-update/<name>/`, one folder per wiki. The Write tool is
   pre-approved only under `/tmp/wiki-update/`. Never write inside a wiki.
   Claude Code applies `Edit(...)` path rules to the Write tool, so the rule
   lets the skill write its sources there and nowhere else.
4. For each picked wiki, run `wiki status --wiki <name> --format json`. When
   `inbox` or any count in `pending` is above 0, the ingest takes those items
   too. Name them in the plan. When `sources` equals `max_sources`, the wiki is
   full: tell the user that the ingest will refuse the new source and move it to
   the wiki's `inbox/`.
5. When some content fits no picked wiki, plan one new wiki for it with the
   steps in "New wiki" below, as part of the same plan. The new wiki counts
   toward the 3. When nothing fits any wiki, the new wiki is the only target.
   Write its source as in step 3, in `/tmp/wiki-update/<new-name>/`.
6. Show the plan, then ask whether to run it. The plan lists:
   - each wiki, with its path and the source file you wrote for it;
   - a short outline of each source;
   - the inbox and pending items each ingest takes too;
   - the new wiki, if any: name, description, profile, path and its source file;
   - that each ingest is a paid run of a few minutes, and commits to the wiki;
   - that each source stays in the wiki's `raw/` and uses one of its source
     slots.
7. Wait for an explicit yes. Anything else is a no. A yes covers only the plan
   you showed: if the plan changes, show it again and ask again.
8. If the plan has a new wiki, create it now (last step of "New wiki").
9. For each wiki, one at a time, run `wiki ingest --wiki <name> --yes "<file>"`
   as its own Bash call, with a 10-minute timeout (600000 ms). It is not
   pre-approved, so the user sees a permission prompt. If the user denies it,
   stop. When step 8 created that wiki, say: "The new wiki `<name>` exists and
   is empty." Give the command to run later,
   `wiki ingest --wiki <name> "<file>"`.
10. Report each outcome. Relay the ingest's summary lines: the per-source
    status, the `created:` and `updated:` pages, and any `!` line (a reviewed
    page was touched; the user should check it). Then:
    - `accepted: … merged into …` means the ingest is committed in the wiki. Say
      so, and say that undo is a `git revert` of that commit in the wiki.
    - `refused: … exceed the cap` and then `nothing to do` means the wiki is
      full. The source was moved to the wiki's `inbox/`; the wiki is unchanged.
      Say so, and pass on the hint: start a new wiki or delete obsolete raw
      sources.
    - `nothing to do` alone means the ingest found no work; the wiki is
      unchanged.
    - Exit code 1 with `rejected: lint found …` means lint failed and the run
      rolled back; the wiki is unchanged. Say where the source file is. The user
      can run `wiki ingest --wiki <name> "<file>"` in a terminal to review it at
      the gate.
    - Any other failure: show the error.

    When step 8 created the wiki and its ingest committed nothing, say: "The new
    wiki stays, empty."

Never retry a failed ingest on your own. Run each `wiki` command as its own Bash
call, with no `;`, `&&` or pipes: only such calls match the permission rules.

## The source

{session_source}

## New wiki

{create_steps}
