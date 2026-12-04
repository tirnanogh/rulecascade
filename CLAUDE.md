# rulecascade: notes for Claude Code

Nested rules, written in YAML, that set values on the rows of a table.

- Each rule selects rows (conditions on fields: `include` a list of values, `exclude`,
  `match` regexes, `match_not`), then `apply` sets values on them.
- Child `rules` only see the rows their parent selected, and narrow them further.
- Rules run in order, so a later or deeper rule overrides earlier ones: specific beats general.
- `explain()` tells, for each row and value, which rule set it (audit trail).

## Design decisions (keep them)

- The core works on plain rows (`dict[str, object]`). pandas / polars support comes as thin
  adapters on top, never as a hard dependency.
- Rule files are validated into typed, frozen objects on load, with error messages that name the
  rule and the field. Unknown keys are errors (a misspelt key must never be silently ignored).

## Environment

- Python is managed by **uv**: always `uv run <cmd>`, never bare `python`/`pip`.
  Add dependencies with `uv add` (or `uv add --group dev`), never by hand. `uv.lock` is local only (not committed).
- Work happens on the developer's own machine with the project `.venv`.
  `.devcontainer/` is an optional extra. Don't assume you are inside it.

## Before calling a change done

```sh
uv run ruff check
uv run pyright
uv run pytest
```

All three must be clean.

## Conventions

- **pyright strict**: full annotations, no `Any`, no `cast` or `# type: ignore` to silence errors.
- **No auto-formatter** (no `ruff format`, no Black): Python's indentation is already syntax,
  and hand alignment (e.g. of `=` in a block of assignments) is intentional. Keep the existing
  layout. Don't reflow or "tidy" code that isn't part of the change.
- **Comments**: few, but one above each step of an algorithm and above each dense line,
  saying in plain words what it does. Leave a blank line before each commented step.
- **Docstrings** close with `"""` on the last line of text, then a blank line before the code.
- **Prose** (comments, docstrings, docs, commits): no semicolons and no long dashes. Use full stops,
  commas or new sentences.
- **Plain types**: `dict`, `list` and `tuple` in annotations, not `Mapping`, `Sequence` or `Iterable`.
  Keep it simple even if a caller sometimes needs to annotate. `Callable` and `Iterator` are fine.
- **ruff** is used as a linter only: no `# noqa`. If a rule is wrong for this project, discuss removing it from `pyproject.toml`.
- Readable code first. Optimise only when a measurement says so.
- Tests build small rule sets and rows inside the test, so each test reads as a spec.
  Test names describe behaviour (`test_child_rule_overrides_parent`...).
- Examples use made-up domains (e.g. a library's loan periods, shipping fees), never real
  companies or products.
- Everything (code, comments, docs, commits) in English.
- README section "How it was built": the author's voice, real decisions only, never mention
  formatting or formatters.
