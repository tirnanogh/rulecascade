# rulecascade

**Nested YAML rules that set values on table rows, from general to specific, with an audit trail
of which rule set what.**

> Status: early development (0.1.0.dev0).

## Why

Some settings depend on several fields at once. There's a default, exceptions for some groups,
and exceptions to those exceptions. Written as code, that becomes a pile of `if`s that only a
developer can read. Written as a flat lookup table, it repeats itself and nobody sees the
policy anymore. Written as a tree of rules, it reads like the policy it describes, and people
who are not developers can review it.

I built it so non-tech people could configure a notebook without touching the code. It only
filters rows and sets values. No query language, no logic to learn.

The idea is to harmonize by default and diverge with a reason. Each exception is a rule with a
name, and the trail shows which one applied.

## Example

How long to keep customer data (`retention.yaml`):

```yaml
rules:
  - name: default
    apply: {keep_months: 3, storage: hot}

  - name: long contracts
    when: {customer: [beta-fab, delta-chips]}
    apply: {keep_months: 12}
    rules:
      - name: debug                       # only sees long contracts
        when: {product: {match: ["-dbg$"]}}
        apply: {keep_months: 3}

  - name: raw
    when: {kind: raw}
    apply: {keep_months: 1, storage: cold}
```

On a table (pandas or polars), with the audit trail:

```python
import pandas as pd
from rulecascade import load
from rulecascade.frames import apply_pandas

rules = load("retention.yaml")
datasets = pd.DataFrame({
    "customer": ["alpha-labs", "beta-fab", "beta-fab", "delta-chips"],
    "product":  ["x100", "x200", "x200-dbg", "x300"],
    "kind":     ["summary", "summary", "summary", "raw"],
})
apply_pandas(rules, datasets, trail=True)
```

```
   customer  product    kind  keep_months      keep_months__rule storage storage__rule
 alpha-labs     x100 summary            3                default     hot       default
   beta-fab     x200 summary           12         long contracts     hot       default
   beta-fab x200-dbg summary            3 long contracts > debug     hot       default
delta-chips     x300     raw            1                    raw    cold           raw
```

Or one row at a time, with every step:

```python
from rulecascade import explain
print(explain(rules, {"customer": "beta-fab", "product": "x200-dbg", "kind": "summary"}))
```

```
default                 keep_months = 3    (overridden)
default                 storage = 'hot'
long contracts          keep_months = 12   (overridden)
long contracts > debug  keep_months = 3
```

Plain rows work too, with no dependency beyond PyYAML: `apply(rules, rows)` takes and returns a
list of dicts, and `evaluate(rules, row)` returns the decided values with the deciding rule of each.

## When to use it

Anywhere a value has a default and exceptions that depend on several fields:

- **Data retention** per customer, product or data kind (the original use)
- **Cost analysis**, like storage cost or price tier per customer, with contract exceptions
- **Forecasting assumptions**, like a growth rate or sizing factor per segment, with overrides
- **Service levels**, like a support tier or SLA per customer and product
- **Ops defaults**, like alert thresholds or owners per environment and team
- **Infra inventory**, like a backup policy, patch window or sizing per host, service or environment

## When not to

If filtering and setting values covers what you need, there's no reason to reach for something
heavier. That's the niche. Beyond it:

- **Joins, aggregations or real queries?** Use SQL or pandas.
- **Logic that chains decisions** (one result feeding the next rule)? A full rule engine fits better.

## Rules

| Key | Meaning |
|---|---|
| `name` | Required. Shows up in `explain()` and in the trail, as a path like `long contracts > debug`. |
| `when` | Conditions, one per field. All must hold. A missing `when` selects every row. |
| `apply` | Values to set on the selected rows. |
| `rules` | Child rules. They only see the rows their parent selected. |

Conditions on a field:

| Form | Meaning |
|---|---|
| `kind: raw` / `kind: [raw, debug]` | Short for `include`. |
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
rules[0] 'raw'.when.kind: unknown key 'exlude' (did you mean 'exclude'?)
```

## Compared with

- **pandas `.loc` chains or `np.select`** do the same in code, which is fine for a developer.
  rulecascade keeps the policy in a file someone else can read and edit, and says which rule set
  each value.
- **SQL `CASE`** works where the data lives. Nested exceptions become a long, ordered list of
  `WHEN`s, and nothing records which one applied.
- **Hiera or kustomize overlays** share the idea (a default, then overrides), for config files
  along a fixed hierarchy. rulecascade applies it to table rows, with conditions on any field.
- **Rule engines** like Drools or durable_rules chain decisions and come with their own language.
  rulecascade only filters and sets values, so there's less to learn and less to get wrong.

## How it was built

<!-- DRAFT from real events, to rewrite in my own voice. -->

The design is mine. I wrote the first version at a previous job, for the capacity forecasting
notebooks. It decided how long data was kept, per customer and per product, with exceptions on
top of exceptions. The default came from usage data, which showed data older than three months
was viewed less than 1% of the time. Non-tech people edited the rules, and the notebook did the
rest. It worked on pandas DataFrames and fit in under fifty lines.

For this version, I set the direction and Claude Code wrote most of the code. These are the
choices that came out of it.

- **The niche stays small.** Filtering and setting values, nothing else. No query language and
  no chained decisions, because the people editing the rules aren't developers.
- **A real example.** The first README used a made-up library loan policy. I asked for data
  retention instead, my original use, because it speaks to forecasting and cost analysis.
- **Mistakes are caught on load.** Claude proposed validating rule files into typed objects,
  with a suggestion for a misspelt key, so a typo can't turn into a condition that quietly does
  nothing.
- **Every value can be explained.** `explain()` and the trail columns answer "why does this row
  get this value?", which the old version couldn't.
- **Several conditions per rule**, instead of one field per rule.
- **Plain rows first.** The engine works on lists of dicts, and pandas and polars are optional
  layers on top.
- **Plain types.** Claude used abstract types like `Mapping` and `Iterable` in the annotations.
  I asked for plain `dict` and `list`. Strict typing is useful, but not at the cost of what makes
  Python easy to read.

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
