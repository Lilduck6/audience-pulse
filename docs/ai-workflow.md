# How this project is built with an AI assistant

Code is written with an AI assistant, mostly Claude Code, in small merge requests. A person reads and merges each one,
and must be able to explain it.

## Context given to the assistant

| What | Where | Why |
|---|---|---|
| Commands, conventions, review questions | `CLAUDE.md` | Loaded in every session |
| User stories with testable criteria | `docs/stories/` | Says what "done" means |
| Decisions and their reasons | `docs/adr/` | Avoids reopening settled questions |

## Tools made for this project

| Tool | What it does | What it does not do |
|---|---|---|
| `story-to-mr` skill | Walks a story to a merge request, tests first | Merge |
| `tenant-reviewer` agent | Read-only review of isolation between organisations | General code review |
| Format hook (`.claude/hooks/format.py`) | Fixes, formats and lints each Python file written | Remove unused imports, type-check, run tests |
| Pre-commit hook (`.githooks/pre-commit`) | Refuses staged secrets | Recognise every kind of secret |

CI repeats the checks, because local hooks can be absent or switched off.

## Frictions met so far

- The assistant cannot start a GitLab pipeline from the web interface. After the account was
  verified, an empty commit was pushed to start one.
- The assistant's permission system refused to let it create a public repository. A person
  created it. This is a guardrail working as intended, and a step to plan for.
- In a session that was moved to the project after it started, the project directory seen by
  hooks is still the first one, so the format hook does nothing there. Start sessions in the
  project folder.
- A test with a stand-in for the chart library passed while the page was still wrong in a real
  browser. Layout is checked by looking at the screen and by browser journeys.
- `npx` downloaded a package that nobody had asked for. The instructions now say to use the
  project's `npm` scripts.
- The commit hook looks for its scanner inside the checkout: a second Git worktree without its
  own `.venv` needs a relay script.
- Two assistant sessions worked on the same repository at the same time. Each wrote in its own
  worktree, and each had to read `develop` again before pushing.
- Building the images again downloads packages, which needs a person's agreement. The browser
  journeys were played locally with older images and the current code mounted; CI builds them.

Defects found in generated code are listed in [ai-review-log.md](ai-review-log.md).
