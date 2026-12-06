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
    """A typo must not turn a condition into one that quietly does nothing."""
    message = error("""
rules:
  - name: magazines
    when:
      kind:
        mach:
          - comic
""")
    assert message == "rules[0] 'magazines'.when.kind: unknown key 'mach' (did you mean 'match'?)"


def test_when_written_twice_is_an_error_with_both_lines() -> None:
    """YAML would keep only the second `when`, dropping the first one's conditions."""
    message = error("""rules:
  - name: audited
    when:
      kind:
        include:
          - raw
    when:
      customer:
        include:
          - delta-chips
""")
    assert message == (
        "rules[0] 'audited': key 'when' is written twice (lines 3 and 7). "
        "Only the last one would count, so write it once with everything under it."
    )


def test_field_written_twice_in_when_is_an_error() -> None:
    message = error("""rules:
  - name: default
  - name: long contracts
    when:
      customer:
        include:
          - beta-fab
      customer:
        exclude:
          - gamma-wafers
""")
    assert message.startswith("rules[1] 'long contracts'.when: key 'customer' is written twice (lines 5 and 8)")


def test_rules_written_twice_at_the_top_is_an_error() -> None:
    message = error("""rules:
  - name: a
rules:
  - name: b
""")
    assert message.startswith("file: key 'rules' is written twice (lines 1 and 3)")


def test_unknown_rule_key_lists_the_allowed_ones_when_nothing_is_close() -> None:
    message = error("""
rules:
  - name: a
    colour: red
""")
    assert message == "rules[0] 'a': unknown key 'colour' (allowed: name, when, apply, rules)"


def test_error_path_goes_through_nested_rules() -> None:
    message = error("""
rules:
  - name: parent
    rules:
      - name: child
        aply:
          x: 1
""")
    assert message.startswith("rules[0] 'parent'.rules[0] 'child': unknown key 'aply'")


def test_rule_without_name_is_an_error() -> None:
    message = error("""
rules:
  - apply:
      x: 1
""")
    assert message == "rules[0]: every rule needs a `name` (a non-empty string)"


def test_invalid_regex_is_reported_on_load() -> None:
    message = error("""
rules:
  - name: a
    when:
      f:
        match:
          - "(["
""")
    assert "invalid regular expression '(['" in message


def test_wrong_types_are_reported() -> None:
    assert error("rules:\n  name: a") == "rules: expected a list, got dict"
    assert error("rules:\n  - name: a\n    apply:\n      - 1") == "rules[0] 'a'.apply: expected a mapping (key: value), got list"
    assert error("- just a list") == "file: expected a mapping (key: value), got list"


def test_values_without_include_are_an_error() -> None:
    """There is one way to list values, so a rule always says what it does with them."""
    message = error("""
rules:
  - name: a
    when:
      kind:
        - magazine
        - comic
""")
    assert message == (
        "rules[0] 'a'.when.kind: expected one of include, exclude, match, match_not "
        "with a list under it, got ['magazine', 'comic']"
    )


def test_apply_value_must_be_a_single_value() -> None:
    """A value goes into one cell of the table."""
    message = error("""
rules:
  - name: a
    apply:
      tags:
        - x
        - y
""")
    assert message == "rules[0] 'a'.apply.tags: expected a single value (text, number, true/false), got list"


def test_chain_must_be_true_or_false() -> None:
    assert error("chain: yes please\nrules:") == "chain: expected true or false, got 'yes please'"


def test_full_condition_form() -> None:
    rules = loads("""
rules:
  - name: a
    when:
      borrower:
        include:
          - x
        exclude:
          - y
        match:
          - "^s"
        match_not:
          - "-tmp$"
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
    path.write_text("rules:\n  - name: all\n    apply:\n      x: 1\n", encoding="utf-8")
    assert [r.name for r in load(path).rules] == ["all"]
