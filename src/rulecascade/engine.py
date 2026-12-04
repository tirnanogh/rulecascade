"""Running rules on rows, and explaining the result.

For each row the rules are walked depth first, in file order: a rule that selects the row sets
its values, then its child rules get their turn, then the next rule. So a later rule overrides an
earlier one, and a child overrides its parent: specific beats general."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from rulecascade.model import Row, Rule, RuleSet

PATH_SEPARATOR = " > "


@dataclass(frozen=True, slots=True)
class Step:
    """One rule that selected the row, and the values it set."""

    rule: str                    # path from the top, e.g. "long contracts > debug"
    sets: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the rules decided for one row."""

    values:     Mapping[str, object]    # final value of each field set by a rule
    decided_by: Mapping[str, str]       # field -> path of the rule that set the final value
    steps:      tuple[Step, ...]        # every rule that selected the row, in order


def evaluate(ruleset: RuleSet, row: Row) -> Outcome:
    """What the rules decide for one row, with every rule that selected it."""

    # Collect, in order, every rule that selects the row.
    steps: list[Step] = []
    _walk(ruleset.rules, row, "", steps)

    # Replay their values in that order, so the last rule to set a field wins.
    values:     dict[str, object] = {}
    decided_by: dict[str, str]    = {}
    for step in steps:
        for field, value in step.sets.items():
            values[field]     = value
            decided_by[field] = step.rule

    return Outcome(values=values, decided_by=decided_by, steps=tuple(steps))


def apply(ruleset: RuleSet, rows: Iterable[Row]) -> list[dict[str, object]]:
    """Return a copy of each row with the values the rules set. The input rows are not changed."""

    return [{**row, **evaluate(ruleset, row).values} for row in rows]


def explain(ruleset: RuleSet, row: Row) -> str:
    """A readable account of which rules selected the row and which value won.

    Example::

        default                 keep_months = 3    (overridden)
        default                 storage = 'hot'
        long contracts          keep_months = 12   (overridden)
        long contracts > debug  keep_months = 3"""

    outcome = evaluate(ruleset, row)
    if not outcome.steps:
        return "no rule selected this row"

    # One line per value a rule set, flagged when a later rule replaced it.
    lines: list[tuple[str, str, bool]] = []
    for step in outcome.steps:
        for field, value in step.sets.items():
            won = outcome.decided_by[field] == step.rule and outcome.values[field] == value
            lines.append((step.rule, f"{field} = {value!r}", won))
        if not step.sets:
            lines.append((step.rule, "(sets nothing)", True))

    # Align the columns on the longest rule path and value.
    rule_width  = max(len(rule) for rule, _, _ in lines)
    value_width = max(len(text) for _, text, _ in lines)
    return "\n".join(
        f"{rule:<{rule_width}}  {text:<{value_width}}{'' if won else '   (overridden)'}".rstrip()
        for rule, text, won in lines
    )


def _walk(rules: Iterable[Rule], row: Row, parent: str, steps: list[Step]) -> None:
    """Depth first, in file order. A rule that rejects the row hides its children too."""

    for rule in rules:
        if not rule.selects(row):
            continue

        # Record the rule under its full path, then let its children refine the decision.
        path = f"{parent}{PATH_SEPARATOR}{rule.name}" if parent else rule.name
        steps.append(Step(rule=path, sets=rule.apply))
        _walk(rule.rules, row, path, steps)
