# rulecascade

**Nested YAML rules that set values on table rows, from general to specific, with an audit trail
of which rule set what.**

> Status: early development (0.1.0.dev0).

## Why

Some settings depend on several fields at once: a default, exceptions for some groups,
exceptions to those exceptions. Written as code, that becomes a pile of `if`s that only a
developer can read. Written as a flat lookup table, it repeats itself and nobody sees the
policy anymore. Written as a tree of rules, it reads like the policy it describes, and people
who are not developers can review it.

## Example

A library's loan policy (`loans.yaml`):

```yaml
rules:
  - name: default
    apply: {loan_weeks: 3, renewable: true}

  - name: magazines
    when: {kind: [magazine, comic]}
    apply: {loan_weeks: 1}
    rules:
      - name: staff                       # only sees magazines
        when: {borrower: {match: ["^staff-"]}}
        apply: {loan_weeks: 4}

  - name: reference
    when: {kind: reference}
    apply: {loan_weeks: 0, renewable: false}
```

On a table (pandas or polars), with the audit trail:

```python
import pandas as pd
from rulecascade import load
from rulecascade.frames import apply_pandas

rules = load("loans.yaml")
books = pd.DataFrame({
    "title":    ["Dune", "Wired", "Wired", "Atlas"],
    "kind":     ["novel", "magazine", "magazine", "reference"],
    "borrower": ["reader-7", "reader-7", "staff-12", "reader-3"],
})
apply_pandas(rules, books, trail=True)
```

```
title      kind borrower  loan_weeks  loan_weeks__rule  renewable renewable__rule
 Dune     novel reader-7           3           default       True         default
Wired  magazine reader-7           1         magazines       True         default
Wired  magazine staff-12           4 magazines > staff       True         default
Atlas reference reader-3           0         reference      False       reference
```

Or one row at a time, with every step:

```python
from rulecascade import explain
print(explain(rules, {"title": "Wired", "kind": "magazine", "borrower": "staff-12"}))
```

```
default            loan_weeks = 3     (overridden)
default            renewable = True
magazines          loan_weeks = 1     (overridden)
magazines > staff  loan_weeks = 4
```

Plain rows work too, with no dependency beyond PyYAML: `apply(rules, rows)` takes and returns a
list of dicts, and `evaluate(rules, row)` returns the decided values with the deciding rule of each.

## Rules

| Key | Meaning |
|---|---|
| `name` | Required. Shows up in `explain()` and in the trail, as a path: `magazines > staff`. |
| `when` | Conditions, one per field; all must hold. A missing `when` selects every row. |
| `apply` | Values to set on the selected rows. |
| `rules` | Child rules. They only see the rows their parent selected. |

Conditions on a field:

| Form | Meaning |
|---|---|
| `kind: magazine` / `kind: [magazine, comic]` | Short for `include`. |
| `include: [...]` | The value is one of these (compared as is: `1` is not `"1"`). |
| `exclude: [...]` | The value is none of these. |
| `match: [regex, ...]` | The value (as text) contains a match for one of these. |
| `match_not: [regex, ...]` | The value matches none of these. |

A row with no value for a field never passes a `match` or `match_not` condition on it.

**Order is priority:** rules run top to bottom, each child right after its parent. A later rule
overrides an earlier one, and a child overrides its parent, so specific rules come after general
ones, exactly as you would write the policy in words.

**Mistakes are caught on load**, with the place they happened:

```
rules[0] 'magazines'.when.kind: unknown key 'exlude' (did you mean 'exclude'?)
```

## How this was built

<!-- DRAFT from real events, to rewrite in my own voice. -->

I wrote the first version of this at a previous job, to decide how long data was kept, per
customer and per product, with exceptions on top of exceptions. It worked on pandas DataFrames and
fit in about forty lines.

This version was rewritten with Claude Code, from my original design. Things that changed:

- **A bug the rewrite found:** the original read the key `exlude` instead of `exclude`, so
  exclusions were silently ignored for years. Here every key is checked on load and a typo is an
  error with a suggestion. That one is in the tests.
- **Several conditions per rule** instead of one field per rule.
- **`explain()` and the trail columns**: the question people always asked was "why does this row
  get this value?", and the old version could not answer it.
- **The engine works on plain rows**, and pandas and polars are optional layers on top.
- **Strict typing from the first line**, my first project with it.

## Development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```sh
uv sync
uv run pytest      # tests
uv run pyright     # types (strict)
uv run ruff check  # lint (bug patterns only)
```

An optional devcontainer (VS Code *Reopen in Container*, or GitHub Codespaces) is also provided.

## License

MIT
