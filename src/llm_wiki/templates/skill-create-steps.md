1. Take the rows of `wiki status --all --brief --format json`; run it if you
   have not yet. Propose a kebab-case name, such as `payments-api`, that no row
   uses.
2. Write a one-line description that says what belongs and what does not, such
   as "Payments API design and operations; not the web shop front end."
   `wiki-lookup` picks wikis by this line alone. The description must not
   contain `'`, backticks or `$`: it goes in single quotes on the command line.
3. Pick the profile: `software`, unless the content is not about software; then
   `general`.
4. Run the dry run. It is pre-approved, writes nothing and runs every check the
   real run does:

   ```sh
   wiki init --dry-run --name <name> --profile <profile> --description '<description>'
   ```

   On success it prints one line: `would create wiki <name> at <path>`.

5. If the dry run says to set `wikis_dir`, ask the user for a folder. Run the
   dry run again with the path right after `--dry-run`:
   `wiki init --dry-run "<folder>/<name>" --name <name> …`. Keep `--dry-run`
   first, or the call is not pre-approved.
6. If the line says `would register existing wiki`, a wiki already lives there.
   Propose another name, or ask the user whether to update that wiki instead.
7. If the dry run fails for another reason, such as a missing git identity, show
   the error and stop.
8. If the line says `inside existing git repository <repo>`, the path is inside
   a git repo. Do not create a wiki there: its files would stay uncommitted in
   that repo, so the ingest cannot run. Tell the user why, and ask for a folder
   outside any git repo. Run the dry run again with `"<folder>/<name>"` right
   after `--dry-run`.
9. If the user gives no folder outside a git repo, stop planning the new wiki.
   Create no wiki, and never pick a folder yourself. When the plan has other
   targets, keep them, and say which content stays uncaptured. Otherwise stop.
   Say that setting `wikis_dir` in the user config avoids the question.
10. In the plan, show the name, the description, the profile and the path.
11. After the user's explicit yes to the plan, run the same command without
    `--dry-run`, as its own Bash call. Keep any path you passed. Create the wiki
    before you ingest into it.
