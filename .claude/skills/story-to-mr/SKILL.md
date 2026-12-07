---
name: story-to-mr
description: Take a user story of this project from acceptance criteria to a merge request, tests first. Use when asked to implement a story, a PULSE ticket or a new feature.
---

# From user story to merge request

Work through the steps in order. Do not skip the checks.

1. **Story.** Find or write `docs/stories/<number>-<slug>.md`: who wants what and why, then
   acceptance criteria that can each be tested, then what is out of scope. If a criterion is
   ambiguous in a way that changes what gets built, ask before writing code.
2. **Branch.** `feature/PULSE-<n>-<slug>` from an up-to-date `develop`.
3. **Tests first.** One test per acceptance criterion, plus the failure cases (invalid input,
   empty data, a user of another organisation). Run them and watch each fail for the expected
   reason.
4. **Code.** The smallest change that makes them pass. No feature the story did not ask for.
5. **Verify.** `ruff check .`, `ruff format --check .`, `mypy data api`, `pytest`, and the web
   checks if `web/` changed. Read the output; do not assume.
6. **Isolation review.** If a route, a query, a table or a migration changed, ask the
   `tenant-reviewer` agent to review the diff, and fix what it finds with a test first.
7. **Record.** Add each defect actually found in generated code to `docs/ai-review-log.md`.
   Add an ADR in `docs/adr/` when a decision was taken that someone could question later.
8. **Merge request.** Target `develop`. The description states what changed, why, how it was
   verified, what was not verified, and answers the review questions in `CLAUDE.md`.

A person reads and merges. Never merge on their behalf.
