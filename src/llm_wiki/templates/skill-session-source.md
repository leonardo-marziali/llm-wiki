Write each source in this shape. Replace every `<…>` and drop a heading that
would stay empty:

```markdown
# <topic>

Session summary from <repo> on branch <branch>, <yyyy-mm-dd>.

## Facts

- As-is: <what is true now, with the file or command that shows it>
- To-be: <what is planned, and where the plan is written>

## Decisions

- <decision>, because <reason>. Rejected: <alternative>, because <reason>.

## Conventions and commands

- <rule, command or gotcha, exactly as typed>

## Open questions

- <what is still unclear>

## Evidence

- <file paths, commit hashes, commands run and their result>
```

Rules for the source:

- Keep only lasting knowledge: what a future session would need to know.
- Leave out secrets, tokens, keys, passwords, personal data and small talk.
- Start each fact with `As-is:` (true now) or `To-be:` (planned). Never mix the
  two in one bullet.
- Keep a guess only when you mark it `Unverified:` at the start of its bullet.
- Copy identifiers, versions, paths, commands and numbers exactly.
- Write one file per target wiki. Each file holds only what fits that wiki's
  description.
