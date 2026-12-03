"""Rule files are checked on load, with messages that say where the problem is."""

import re
from pathlib import Path

import pytest

from rulecascade import Condition, RuleError, load, loads


def error(text: str) -> str:
    with pytest.raises(RuleError) as exc:
        loads(text)
    return str(exc.value)


def test_misspelt_key_is_an_error_with_a_suggestion() -> None:
    """The original engine read `exlude` and silently ignored `exclude`. Never again."""
    message = error("""
rules:
  - name: magazines
    when: {kind: {exlude: [comic]}}
""")
    assert message == "rules[0] 'magazines'.when.kind: unknown key 'exlude' (did you mean 'exclude'?)"


def test_unknown_rule_key_lists_the_allowed_ones_when_nothing_is_close() -> None:
    message = error("rules: [{name: a, colour: red}]")
    assert message == "rules[0] 'a': unknown key 'colour' (allowed: name, when, apply, rules)"


def test_error_path_goes_through_nested_rules() -> None:
    message = error("""
rules:
  - name: parent
    rules:
      - name: child
        aply: {x: 1}
""")
    assert message.startswith("rules[0] 'parent'.rules[0] 'child': unknown key 'aply'")


def test_rule_without_name_is_an_error() -> None:
    assert error("rules: [{apply: {x: 1}}]") == "rules[0]: every rule needs a `name` (a non-empty string)"


def test_invalid_regex_is_reported_on_load() -> None:
    assert "invalid regular expression '(['" in error("rules: [{name: a, when: {f: {match: ['([']}}}]")


def test_wrong_types_are_reported() -> None:
    assert error("rules: {name: a}") == "rules: expected a list, got dict"
    assert error("rules: [{name: a, apply: [1]}]") == "rules[0] 'a'.apply: expected a mapping (key: value), got list"
    assert error("- just a list") == "file: expected a mapping (key: value), got list"


def test_condition_shorthands_mean_include() -> None:
    rules = loads("""
rules:
  - name: a
    when:
      kind: magazine
      shelf: [1, 2]
""")
    assert rules.rules[0].conditions == (
        Condition(field="kind", include=("magazine",)),
        Condition(field="shelf", include=(1, 2)),
    )


def test_full_condition_form() -> None:
    rules = loads("""
rules:
  - name: a
    when:
      borrower: {include: [x], exclude: [y], match: ["^s"], match_not: ["-tmp$"]}
""")
    (condition,) = rules.rules[0].conditions
    assert condition == Condition(
        field     = "borrower",
        include   = ("x",),
        exclude   = ("y",),
        match     = (re.compile("^s"),),
        match_not = (re.compile("-tmp$"),),
    )


def test_empty_file_section_gives_no_rules() -> None:
    assert loads("rules:").rules == ()


def test_load_reads_a_file(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text("rules: [{name: all, apply: {x: 1}}]", encoding="utf-8")
    assert [r.name for r in load(path).rules] == ["all"]
