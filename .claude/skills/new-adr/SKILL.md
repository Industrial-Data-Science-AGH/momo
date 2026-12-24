---
name: new-adr
description: Write an Architecture Decision Record in docs/adr/, or supersede an existing one. Use when the team makes or proposes an architectural decision (tooling, Docker, Python version, hardware, simulation setup, data format) or asks to "write an ADR" or "record this decision".
---

# Write an ADR

Architectural decisions are recorded in `docs/adr/`. Keep ADRs short: context, decision, consequences. Use `docs/adr/0001-no-docker-for-now.md` as the reference for style and length.

## Steps

1. List `docs/adr/` and take the next free number, zero-padded to four digits (`0002`, `0003`, ...).
2. Name the file `NNNN-short-kebab-case-title.md`, describing the decision, e.g. `0002-use-python-3-12.md`.
3. Use this template:

   ```markdown
   # ADR NNNN: <Decision in a few words>

   - **Status:** Proposed
   - **Date:** YYYY-MM-DD
   - **Deciders:** TODO (team members and supervisor)

   ## Context

   <The problem and the facts that matter for the decision.>

   ## Decision

   <What we decided, stated plainly.>

   ## Consequences

   **Positive**

   - ...

   **Negative**

   - ...

   ## Revisit when

   - <Conditions under which we would reconsider.>
   ```

4. Set the status to `Proposed`. Only the team changes it to `Accepted` after review. Use today's date.

## Rules

- Do not invent facts, reasons or decision makers. If you do not know who decided or why, write a TODO or ask the user.
- Write the ADR in English.
- Include the negative consequences honestly. An ADR with only positives is not useful.
- An ADR is one topic, so put it in its own PR (branch e.g. `docs/adr-0002-python-version`, commit e.g. `docs: add ADR 0002 on the Python version`).

## Changing an earlier decision

Do not delete or rewrite an old ADR. Write a new ADR for the new decision, and in the old one change only the status line to:

```markdown
- **Status:** Superseded by [ADR NNNN](NNNN-new-title.md)
```

Then update `AGENTS.md` if it describes the old decision.
