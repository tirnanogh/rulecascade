# rulecascade

**Nested YAML rules that set values on table rows, from general to specific, with an audit trail
of which rule set what.**

**[See the example notebook](examples/retention.ipynb)**, a data retention policy applied to
2,400 datasets, ending on the storage bill per customer.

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

How long to keep customer data, on which storage, and whether to back it up
(`examples/retention.yaml`):

```yaml
# How long customer data is kept, on which storage, and whether it's backed up.
# Rules run from top to bottom. A later rule wins over an earlier one, and a rule
# nested under another only sees the datasets of that rule.

rules:
  # Every dataset starts here, unless a rule below says otherwise.
  - name: default
    apply:
      keep_months: 3
      storage: hot
      backup: false

  # These customers signed for a longer retention.
  - name: long contracts
    when:
      customer:
        include:
          - beta-fab
          - delta-chips
    apply:
      keep_months: 12
    rules:
      # Except for data from debug builds (product name ending in -dbg).
      - name: debug
        when:
          product:
            match:
              - "-dbg$"
        apply:
          keep_months: 3

  # Raw data is big, so it's kept for a short time on cheaper storage.
  - name: raw
    when:
      kind:
        include:
          - raw
    apply:
      keep_months: 1
      storage: cold
    rules:
      # One customer is audited and needs its raw data for longer,
      # except from debug builds.
      - name: audited
        when:
          customer:
            include:
              - delta-chips
          product:
            match_not:
              - "-dbg$"
        apply:
          keep_months: 6

  # Everyone gets backups, except customers still on a trial.
  - name: backups
    when:
      customer:
        exclude:
          - gamma-wafers
    apply:
      backup: true
```

On a pandas table, with the audit trail:

```python
import pandas as pd
from rulecascade import apply, load

rules = load("examples/retention.yaml")
datasets = pd.DataFrame({
    "customer": ["alpha-labs", "beta-fab", "beta-fab", "delta-chips", "gamma-wafers"],
    "product":  ["x100", "x200", "x200-dbg", "x300", "x100"],
    "kind":     ["summary", "summary", "summary", "raw", "summary"],
})
result = apply(rules, datasets, trail=True)
result[["customer", "product", "kind", "keep_months", "keep_months__rule", "storage", "backup"]]
```

```
    customer  product    kind  keep_months    keep_months__rule storage  backup
  alpha-labs     x100 summary            3              default     hot    True
    beta-fab     x200 summary           12       long contracts     hot    True
    beta-fab x200-dbg summary            3 long contracts|debug     hot    True
 delta-chips     x300     raw            6          raw|audited    cold    True
gamma-wafers     x100 summary            3              default     hot   False
```

[examples/retention.ipynb](examples/retention.ipynb) runs the same policy on 2,400 made-up
datasets, works out the monthly storage bill and charts it per customer and per rule. The policy
sits in an editable cell, so you can change a rule, run all, and see the bill move.

## When to use it

It's a good fit for the exceptions contracts are full of. One customer negotiated a longer
retention, another is still on a trial, one product line has its own terms. Each exception is a
named rule, and the trail shows which one applies to which row.

More generally, anywhere a value has a default and exceptions that depend on several fields:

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
- **Decisions that depend on each other in complex ways** (inference, conflict resolution)? A full
  rule engine fits better. Simple chaining, like naming a group once, is covered by `chain: true`.

## Rules

| Key | Meaning |
|---|---|
| `name` | Required. Shows up in the trail, as a path like `long contracts\|debug`. |
| `when` | Conditions, one per field. All must hold. A missing `when` selects every row. |
| `apply` | Values to set on the selected rows. |
| `rules` | Child rules. They only see the rows their parent selected. |

Conditions on a field, written under the field name:

| Key | Meaning |
|---|---|
| `include` | A list of values. The value is one of these (compared as is: `1` is not `"1"`). |
| `exclude` | A list of values. The value is none of these. |
| `match` | A list of regexes. The value (as text) contains a match for one of these. |
| `match_not` | A list of regexes. The value matches none of these. |

A row with no value for a field never passes a `match` or `match_not` condition on it.

**Order is priority:** rules run top to bottom, each child right after its parent. A later rule
overrides an earlier one, and a child overrides its parent, so specific rules come after general
ones, exactly as you would write the policy in words.

**Chaining is off by default.** Conditions read the table as it came in, so each rule can be
read on its own. Put `chain: true` at the top of the file to let conditions see the values
earlier rules set. It's handy to name a group once and use the name in later rules, instead of
repeating the list behind it:

```yaml
chain: true
rules:
  - name: long contracts
    when:
      customer:
        include:
          - beta-fab
          - delta-chips
    apply:
      contract: long

  - name: long retention
    when:
      contract:
        include:
          - long
    apply:
      keep_months: 12
```

With chaining on, order decides which rows a rule sees, not only which value wins. The trail
still names the rule that set each value.

**Mistakes are caught on load**, with the place they happened:

```
rules[2] 'raw'.when.kind: unknown key 'mach' (did you mean 'match'?)
```

## Compared with

The same retention policy, written with tools you probably already have. Both give the same
result as rulecascade on the 2,400 datasets of the notebook.

**pandas**, top to bottom like the YAML, each line overriding the ones before:

```python
df = datasets.copy()
df["keep_months"], df["storage"], df["backup"] = 3, "hot", False

long_contract = df["customer"].isin(["beta-fab", "delta-chips"])
df.loc[long_contract, "keep_months"] = 12
df.loc[long_contract & df["product"].str.contains("-dbg$"), "keep_months"] = 3

raw = df["kind"] == "raw"
df.loc[raw, ["keep_months", "storage"]] = [1, "cold"]
df.loc[raw & (df["customer"] == "delta-chips") & ~df["product"].str.contains("-dbg$"), "keep_months"] = 6

df.loc[df["customer"] != "gamma-wafers", "backup"] = True
```

It's short, fast, and needs nothing else. It's the right choice when the people who own the
policy write Python. rulecascade moves the policy into a file someone else can edit, gives each
exception a name, and records which one set each value.

**SQL**, where the first matching `WHEN` wins, so the specific cases come first:

```sql
SELECT *,
  CASE
    WHEN kind = 'raw' AND customer = 'delta-chips' AND product NOT LIKE '%-dbg' THEN 6
    WHEN kind = 'raw'                                                         THEN 1
    WHEN customer IN ('beta-fab', 'delta-chips') AND product LIKE '%-dbg'    THEN 3
    WHEN customer IN ('beta-fab', 'delta-chips')                              THEN 12
    ELSE 3
  END AS keep_months,
  CASE WHEN kind = 'raw' THEN 'cold' ELSE 'hot' END AS storage,
  customer <> 'gamma-wafers' AS backup
FROM datasets
```

It runs where the data lives, with no Python at all. Each value gets its own `CASE`, so a rule
that sets two values (like `raw`) is written twice, and a parent's condition is repeated in each
of its children. rulecascade keeps a rule and its exceptions in one place, in the order you'd
explain them.

Two more tools share part of the idea.

- **Hiera or kustomize overlays** do the same thing (a default, then overrides) for config files
  along a fixed hierarchy. rulecascade applies it to table rows, with conditions on any field.
- **Rule engines** like Drools or durable_rules chain decisions, one result feeding the next
  rule, with their own language. rulecascade only filters and sets values, with simple chaining
  at most, so there's less to learn.

## How it was built

<!-- DRAFT from real events, to rewrite in my own voice. -->

The design is mine. I wrote the first version at a previous job, for the capacity forecasting
notebooks. It decided how long data was kept, per customer and per product, with exceptions on
top of exceptions. Non-tech people edited the rules, and the notebook did the rest. It worked on
pandas DataFrames and fit in under fifty lines.

For this version, I set the direction and Claude Code wrote most of the code. These are the
choices that came out of it.

- **The niche stays small.** Filtering and setting values, nothing else. No query language and
  no chained decisions, because the people editing the rules aren't developers.
- **A real example.** The first README used a made-up library loan policy. I asked for data
  retention instead, my original use, because it speaks to forecasting and cost analysis.
- **Mistakes are caught on load.** Claude proposed validating rule files into typed objects,
  with a suggestion for a misspelt key, so a typo can't turn into a condition that quietly does
  nothing.
- **Every value says which rule set it.** The trail columns name the deciding rule by its full
  path, which the old version couldn't. Claude also wrote an `explain()` that listed every
  override for one row. I dropped it, since the trail covers what people ask.
- **The engine keeps my original's shape.** Claude's first engine matched the spec. It passed
  every test, and the example notebook ran on realistic data. I could follow the code, but it
  didn't sit right with me, and stepping through a test in the debugger showed why. It went row by row, which isn't how I think about the problem. I asked
  for the shape I had, rule by rule on sets of rows, each child seeing only its parent's rows.
  Tests check what the code does, not how, so I wrote the how into CLAUDE.md as well. More in
  [docs/mental-map.md](docs/mental-map.md).
- **Several conditions per rule**, instead of one field per rule.
- **pandas only.** Claude first built the engine on plain Python rows, with pandas as an
  optional layer. It worked, but turning a table into dicts cost memory and time, and I often
  work on DataFrames with millions of rows. So it's pandas only now, like my original.

## Development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```sh
uv sync
uv run pytest      # tests, including a run of the example notebook
uv run pyright     # types (strict)
uv run ruff check  # lint (bug patterns only)
```

To rebuild the example data and save the notebook with fresh outputs:

```sh
uv run python examples/make_datasets.py
cd examples
uv run jupyter nbconvert --to notebook --execute --inplace retention.ipynb
```

An optional devcontainer (VS Code *Reopen in Container*, or GitHub Codespaces) is also provided.

## License

MIT
