# rulecascade

**Nested YAML rules that set values on table rows, from general to specific, with an audit trail
of which rule set what.**

> Status: early development. The outline below is the plan; sections fill in as the code lands.

## Why

<!-- Business settings that depend on several fields: a default, exceptions per group, exceptions
     to the exceptions. As code it becomes a pile of ifs; as a flat table it repeats itself.
     As a tree of rules it reads like the policy it describes. -->

## Example

<!-- A small made-up policy in YAML (e.g. loan periods in a library: default 3 weeks, magazines
     1 week, reference books never, except for staff...), the input rows, the output, and
     explain() showing which rule decided each value. -->

## Rules

<!-- include / exclude / match / match_not, apply, child rules, order = priority. -->

## How this was built

<!-- In my own words: I wrote the original at a previous job to drive a data-retention policy.
     Rewritten with Claude Code to reproduce it and improve it. What I kept, what I changed,
     what I turned down. -->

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
