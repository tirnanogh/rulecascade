"""Rule model and loading: YAML -> validated, typed, frozen rules.

A rule file looks like this::

    rules:
      - name: default
        apply:
          loan_weeks: 3
      - name: magazines
        when:
          kind:
            include:
              - magazine
              - comic
        apply:
          loan_weeks: 1
        rules:
          - name: staff
            when:
              borrower:
                match:
                  - "^staff-"
            apply:
              loan_weeks: 4

Every key is checked on load: a misspelt key is an error that names the rule, not a condition
that silently does nothing."""

import difflib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypeGuard

import numpy as np
import numpy.typing as npt
import pandas as pd
import yaml

type Positions = npt.NDArray[np.intp]
"""Row positions in a frame (0 for the first row), like `iloc` takes them."""

type Mask = npt.NDArray[np.bool_]
"""One True/False per row position: whether a condition or rule selects it."""

type Columns = dict[str, npt.NDArray[np.object_]]
"""The columns the rules write: column name -> one value per row."""

FILE_KEYS      = ("chain", "rules")
RULE_KEYS      = ("name", "when", "apply", "rules")
CONDITION_KEYS = ("include", "exclude", "match", "match_not")


class RuleError(ValueError):
    """A rule file is invalid. The message says where (rule path and key) and what is wrong."""


@dataclass(frozen=True, slots=True)
class Condition:
    """A test on one column. All the lists given must agree for a row to be selected."""

    field:     str
    include:   tuple[object, ...]          = ()
    exclude:   tuple[object, ...]          = ()
    match:     tuple[re.Pattern[str], ...] = ()
    match_not: tuple[re.Pattern[str], ...] = ()

    def mask(self, frame: pd.DataFrame, rows: Positions, written: Columns) -> Mask:
        """Which of `rows` (positions in `frame`) the condition selects.

        Only this condition's column is read, for those rows. If the rules already wrote that
        column (`written`, when chaining), it's read from there instead of from the frame. A column
        found in neither counts as empty.

        Why one column for the parent's rows only: tables can be huge, and this never copies the
        whole frame for a rule."""

        # From the column the rules wrote: `[rows]` picks those positions in the numpy array,
        # and the Series wrapper gives it the same methods as a frame column (`isin`, `str`...).
        if self.field in written:
            values = pd.Series(written[self.field][rows], dtype=object)

        # From the frame: `iloc` picks rows by position, not by index label.
        elif self.field in frame.columns:
            values = frame[self.field].iloc[rows]

        # Nowhere: one empty value per row.
        else:
            values = pd.Series([None] * len(rows), dtype=object)

        # Start with every row kept, one True per row. Each test below can only drop rows,
        # since `&=` is an AND, row by row.
        keep = np.ones(len(rows), dtype=np.bool_)

        # `isin` says, per row, whether the value is in the list. `to_numpy` drops the index,
        # so it lines up with `keep` by position, not by label.
        if self.include:
            keep &= values.isin(self.include).to_numpy()

        # The same test, flipped by `~` (NOT): keep the rows whose value isn't in the list.
        if self.exclude:
            keep &= ~values.isin(self.exclude).to_numpy()

        # Regex conditions only apply to values that exist: a missing value matches nothing,
        # and does not count as "not matching" either.
        if self.match or self.match_not:

            # Patterns read text, so turn every value into text (5 becomes "5").
            text = values.astype(str)

            # Drop the missing values: `notna` is True where there is a value (not None or NaN).
            keep &= values.notna().to_numpy()

            # Keep the rows where at least one pattern is found.
            if self.match:
                keep &= _any_match(text, self.match)

            # Keep the rows where no pattern is found, `~` flipping the test.
            if self.match_not:
                keep &= ~_any_match(text, self.match_not)

        return keep


@dataclass(frozen=True, slots=True)
class Rule:
    """Selects rows, sets values on them, and hands the selected rows to its child rules."""

    name:       str
    conditions: tuple[Condition, ...]
    apply:      dict[str, object]
    rules:      tuple["Rule", ...]

    def mask(self, frame: pd.DataFrame, rows: Positions, written: Columns) -> Mask:
        """Which of `rows` (positions in `frame`) the rule selects: all its conditions must agree."""

        # Start with every row kept, one True per row, so a rule without `when` selects them all.
        keep = np.ones(len(rows), dtype=np.bool_)

        # Each condition can only drop rows, since `&=` is an AND, row by row.
        for condition in self.conditions:
            keep &= condition.mask(frame, rows, written)
        return keep


def _any_match(text: "pd.Series[str]", patterns: tuple[re.Pattern[str], ...]) -> Mask:
    """Rows whose text contains a match for at least one of the patterns."""

    # Start with no row found, one False per row. Each pattern can only add rows,
    # since `|=` is an OR, row by row.
    hits = np.zeros(len(text), dtype=np.bool_)

    # `str.contains` says, per row, whether the pattern is found anywhere in the text (a search,
    # not a full match). `to_numpy` drops the index, so it lines up with `hits` by position.
    for pattern in patterns:
        hits |= text.str.contains(pattern).to_numpy(dtype=np.bool_)
    return hits


@dataclass(frozen=True, slots=True)
class RuleSet:
    """The top-level rules of a file, in order: later rules win over earlier ones.

    With `chain`, conditions see the values earlier rules set, so a rule can use a label another
    rule gave (e.g. `contract: long`) instead of repeating the list behind it."""

    rules: tuple[Rule, ...]
    chain: bool = False


# --- loading ---------------------------------------------------------------------------------


def load(path: str | Path) -> RuleSet:
    """Load and validate a YAML rule file."""

    return loads(Path(path).read_text(encoding="utf-8"))


def loads(text: str) -> RuleSet:
    """Load and validate rules from YAML text."""

    # Refuse a key written twice first: loading would keep the last one without a word.
    _check_duplicates(yaml.compose(text), "")

    data: object = yaml.safe_load(text)
    top          = _mapping(data, "file")
    _check_keys(top, FILE_KEYS, "file")

    chain = top.get("chain", False)
    if not isinstance(chain, bool):
        raise RuleError(f"chain: expected true or false, got {chain!r}")

    return RuleSet(rules=_rules(top.get("rules"), "rules"), chain=chain)


def _rules(data: object, where: str) -> tuple[Rule, ...]:
    if data is None:
        return ()
    items = _list(data, where)
    return tuple(_rule(item, f"{where}[{i}]") for i, item in enumerate(items))


def _rule(data: object, where: str) -> Rule:
    raw  = _mapping(data, where)
    name = raw.get("name")
    if not isinstance(name, str) or not name:
        raise RuleError(f"{where}: every rule needs a `name` (a non-empty string)")
    where = f"{where} {name!r}"
    _check_keys(raw, RULE_KEYS, where)

    when  = _mapping(raw.get("when", {}), f"{where}.when")
    apply = _mapping(raw.get("apply", {}), f"{where}.apply")

    # A value goes into one cell of the table, so it can't be a list or a mapping.
    for key, value in apply.items():
        if _is_list(value) or _is_dict(value):
            raise RuleError(f"{where}.apply.{key}: expected a single value (text, number, true/false), got {type(value).__name__}")

    return Rule(
        name       = name,
        conditions = tuple(_condition(field, spec, f"{where}.when.{field}") for field, spec in when.items()),
        apply      = dict(apply),
        rules      = _rules(raw.get("rules"), f"{where}.rules"),
    )


def _condition(field: str, spec: object, where: str) -> Condition:
    """One condition, from the spec under a field name in `when`.

    Why no shorthand for `include`: with one way to write a condition, people who aren't
    developers always see what a rule does with its values. A bare value or list gets a hint."""

    if not _is_dict(spec):
        raise RuleError(f"{where}: expected one of {', '.join(CONDITION_KEYS)} with a list under it, got {spec!r}")

    raw = _mapping(spec, where)
    _check_keys(raw, CONDITION_KEYS, where)
    return Condition(
        field     = field,
        include   = tuple(_list(raw.get("include", []), f"{where}.include")),
        exclude   = tuple(_list(raw.get("exclude", []), f"{where}.exclude")),
        match     = _patterns(raw.get("match", []), f"{where}.match"),
        match_not = _patterns(raw.get("match_not", []), f"{where}.match_not"),
    )


def _patterns(data: object, where: str) -> tuple[re.Pattern[str], ...]:
    patterns: list[re.Pattern[str]] = []
    for i, item in enumerate(_list(data, where)):
        if not isinstance(item, str):
            raise RuleError(f"{where}[{i}]: a pattern must be a string, got {item!r}")
        try:
            patterns.append(re.compile(item))
        except re.error as e:
            raise RuleError(f"{where}[{i}]: invalid regular expression {item!r}: {e}") from e
    return tuple(patterns)


# --- small validation helpers ------------------------------------------------------------------


# YAML gives untyped data. `isinstance(x, dict)` alone would make it `dict[Unknown, Unknown]`,
# which strict typing refuses. These two say what we really know, containers of plain objects.
# (TypeGuard narrows only inside a positive `if`. Python 3.13's TypeIs would also narrow the `else`.)
def _is_dict(data: object) -> TypeGuard[dict[object, object]]:
    return isinstance(data, dict)


def _is_list(data: object) -> TypeGuard[list[object]]:
    return isinstance(data, list)


def _mapping(data: object, where: str) -> dict[str, object]:
    if _is_dict(data):
        result: dict[str, object] = {}
        for key, value in data.items():
            if not isinstance(key, str):
                raise RuleError(f"{where}: keys must be strings, got {key!r}")
            result[key] = value
        return result
    raise RuleError(f"{where}: expected a mapping (key: value), got {type(data).__name__}")


def _list(data: object, where: str) -> list[object]:
    if _is_list(data):
        return data
    raise RuleError(f"{where}: expected a list, got {type(data).__name__}")


def _check_duplicates(node: yaml.Node | None, where: str) -> None:
    """Raise if a key is written twice in the same block, naming the key, both lines and where.

    Why: YAML loading keeps the last of two equal keys, so a second `when` in a rule would
    silently replace the first. This reads the parsed YAML tree, before it becomes data, because
    only the tree still has both keys and their lines."""

    # A list: check each item, with the rule's name in the path when the item has one.
    if isinstance(node, yaml.SequenceNode):
        items: list[yaml.Node] = node.value
        for i, item in enumerate(items):
            _check_duplicates(item, f"{where}[{i}]{_name_in(item)}")

    # A mapping: remember the line of each key, and stop at the first one seen twice.
    elif isinstance(node, yaml.MappingNode):
        pairs: list[tuple[yaml.Node, yaml.Node]] = node.value
        lines: dict[str, int] = {}
        for key, value in pairs:
            if not isinstance(key, yaml.ScalarNode):
                continue
            name: str = key.value
            line      = key.start_mark.line + 1
            if name in lines:
                raise RuleError(
                    f"{where or 'file'}: key {name!r} is written twice (lines {lines[name]} and {line}). "
                    f"Only the last one would count, so write it once with everything under it."
                )
            lines[name] = line
            _check_duplicates(value, f"{where}.{name}" if where else name)


def _name_in(node: yaml.Node) -> str:
    """The `name` of a rule given as a YAML tree, as ` 'name'` for an error path, or ''."""

    if isinstance(node, yaml.MappingNode):
        pairs: list[tuple[yaml.Node, yaml.Node]] = node.value
        for key, value in pairs:
            if isinstance(key, yaml.ScalarNode) and key.value == "name" and isinstance(value, yaml.ScalarNode):
                name: str = value.value
                return f" {name!r}"
    return ""


def _check_keys(raw: dict[str, object], allowed: tuple[str, ...], where: str) -> None:
    for key in raw:
        if key not in allowed:
            hint = difflib.get_close_matches(key, allowed, n=1)
            tip  = f" (did you mean {hint[0]!r}?)" if hint else f" (allowed: {', '.join(allowed)})"
            raise RuleError(f"{where}: unknown key {key!r}{tip}")
