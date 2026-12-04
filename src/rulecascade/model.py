"""Rule model and loading: YAML -> validated, typed, frozen rules.

A rule file looks like this::

    rules:
      - name: default
        apply: {loan_weeks: 3}
      - name: magazines
        when: {kind: [magazine, comic]}          # a list is short for `include`
        apply: {loan_weeks: 1}
        rules:
          - name: staff
            when: {borrower: {match: ["^staff-"]}}
            apply: {loan_weeks: 4}

Every key is checked on load: a misspelt key is an error that names the rule, not a condition
that silently does nothing."""

import difflib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeGuard

import yaml

type Row = Mapping[str, object]
"""One row of a table: field name -> value."""

FILE_KEYS      = ("rules",)
RULE_KEYS      = ("name", "when", "apply", "rules")
CONDITION_KEYS = ("include", "exclude", "match", "match_not")


class RuleError(ValueError):
    """A rule file is invalid. The message says where (rule path and key) and what is wrong."""


@dataclass(frozen=True, slots=True)
class Condition:
    """A test on one field of a row. All the lists given must agree for the condition to hold."""

    field:     str
    include:   tuple[object, ...]          = ()
    exclude:   tuple[object, ...]          = ()
    match:     tuple[re.Pattern[str], ...] = ()
    match_not: tuple[re.Pattern[str], ...] = ()

    def holds(self, row: Row) -> bool:
        value = row.get(self.field)

        if self.include and value not in self.include:
            return False
        if self.exclude and value in self.exclude:
            return False

        # Regex conditions only apply to values that exist: a missing value matches nothing,
        # and does not count as "not matching" either.
        if self.match or self.match_not:
            if value is None:
                return False
            text = str(value)
            if self.match and not any(p.search(text) for p in self.match):
                return False
            if any(p.search(text) for p in self.match_not):
                return False

        return True


@dataclass(frozen=True, slots=True)
class Rule:
    """Selects rows, sets values on them, and hands the selected rows to its child rules."""

    name:       str
    conditions: tuple[Condition, ...]
    apply:      Mapping[str, object]
    rules:      tuple["Rule", ...]

    def selects(self, row: Row) -> bool:
        return all(c.holds(row) for c in self.conditions)


@dataclass(frozen=True, slots=True)
class RuleSet:
    """The top-level rules of a file, in order: later rules win over earlier ones."""

    rules: tuple[Rule, ...]


# --- loading ---------------------------------------------------------------------------------


def load(path: str | Path) -> RuleSet:
    """Load and validate a YAML rule file."""

    return loads(Path(path).read_text(encoding="utf-8"))


def loads(text: str) -> RuleSet:
    """Load and validate rules from YAML text."""

    data: object = yaml.safe_load(text)
    top          = _mapping(data, "file")
    _check_keys(top, FILE_KEYS, "file")
    return RuleSet(rules=_rules(top.get("rules"), "rules"))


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

    return Rule(
        name       = name,
        conditions = tuple(_condition(field, spec, f"{where}.when.{field}") for field, spec in when.items()),
        apply      = dict(apply),
        rules      = _rules(raw.get("rules"), f"{where}.rules"),
    )


def _condition(field: str, spec: object, where: str) -> Condition:
    # Shorthands: `kind: [magazine, comic]` and `kind: magazine` both mean `include`.
    if _is_list(spec):
        return Condition(field=field, include=tuple(spec))
    if not _is_dict(spec):
        return Condition(field=field, include=(spec,))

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


def _check_keys(raw: Mapping[str, object], allowed: tuple[str, ...], where: str) -> None:
    for key in raw:
        if key not in allowed:
            hint = difflib.get_close_matches(key, allowed, n=1)
            tip  = f" (did you mean {hint[0]!r}?)" if hint else f" (allowed: {', '.join(allowed)})"
            raise RuleError(f"{where}: unknown key {key!r}{tip}")
