# rulecascade: notes for Claude Code

Nested rules, written in YAML, that set values on the rows of a table.

- Each rule selects rows (conditions on fields: `include` a list of values, `exclude`,
  `match` regexes, `match_not`), then `apply` sets values on them.
- Child `rules` only see the rows their parent selected, and narrow them further.
- Rules run in order, so a later or deeper rule overrides earlier ones: specific beats general.
- `explain()` tells, for each row and value, which rule set it (audit trail).

## Design decisions (keep them)

- The core works on plain rows (`dict[str, object]`); pandas / polars support comes as thin
  adapters on top, never as a hard dependency.
- Rule files are validated into typed, frozen objects on load, with error messages that name the
  rule and the field. Unknown keys are errors (a misspelt `exclude` must not be silently ignored).

## Environment

- Python is managed by **uv**: always `uv run <cmd>`, never bare `python`/`pip`.
  Add dependencies with `uv add` (or `uv add --group dev`), never by hand. `uv.lock` is local only (not committed).
- Work happens on the developer's own machine with the project `.venv`.
  `.devcontainer/` is an optional extra; don't assume you are inside it.

## Before calling a change done

```sh
uv run ruff check
uv run pyright
uv run pytest
```

All three must be clean.

## Conventions

- **pyright strict**: full annotations, no `Any`, no `cast` or `# type: ignore` to silence errors.
- **No auto-formatter.** Hand alignment (e.g. of `=` in a block) is intentional: keep the existing
  layout, don't reflow code that isn't part of the change.
- **ruff** is a linter for bug patterns only: no `# noqa`.
- Readable code first; optimise only when a measurement says so.
- Tests build small rule sets and rows inside the test, so each test reads as a spec.
- Examples use made-up domains (e.g. a library's loan periods, shipping fees), never real
  companies or products.
- Everything (code, comments, docs, commits) in English.
- README section "How this was built": the author's voice, real decisions only, never mention
  formatting or formatters.
