"""How rules decide values: a small library loan policy, built inside each test."""

from rulecascade import apply, evaluate, explain, loads
from rulecascade.model import Row

LIBRARY = loads("""
rules:
  - name: default
    apply: {loan_weeks: 3, renewable: true}

  - name: magazines
    when: {kind: [magazine, comic]}
    apply: {loan_weeks: 1}
    rules:
      - name: staff
        when: {borrower: {match: ["^staff-"]}}
        apply: {loan_weeks: 4}

  - name: reference
    when: {kind: reference}
    apply: {loan_weeks: 0, renewable: false}
""")


def test_default_rule_applies_to_every_row() -> None:
    assert evaluate(LIBRARY, {"kind": "novel"}).values == {"loan_weeks": 3, "renewable": True}


def test_later_rule_overrides_earlier_one() -> None:
    outcome = evaluate(LIBRARY, {"kind": "reference"})
    assert outcome.values == {"loan_weeks": 0, "renewable": False}
    assert outcome.decided_by == {"loan_weeks": "reference", "renewable": "reference"}


def test_child_rule_overrides_its_parent_only_for_rows_it_selects() -> None:
    assert evaluate(LIBRARY, {"kind": "magazine", "borrower": "staff-12"}).values["loan_weeks"] == 4
    assert evaluate(LIBRARY, {"kind": "magazine", "borrower": "reader-7"}).values["loan_weeks"] == 1


def test_child_rule_never_sees_rows_its_parent_rejected() -> None:
    """`staff` would match this borrower, but the book is not a magazine."""
    outcome = evaluate(LIBRARY, {"kind": "novel", "borrower": "staff-12"})
    assert outcome.values["loan_weeks"] == 3
    assert [s.rule for s in outcome.steps] == ["default"]


def test_values_not_touched_by_a_rule_keep_the_earlier_decision() -> None:
    outcome = evaluate(LIBRARY, {"kind": "comic"})
    assert outcome.values == {"loan_weeks": 1, "renewable": True}
    assert outcome.decided_by == {"loan_weeks": "magazines", "renewable": "default"}


def test_steps_list_every_matching_rule_with_its_path() -> None:
    outcome = evaluate(LIBRARY, {"kind": "magazine", "borrower": "staff-1"})
    assert [s.rule for s in outcome.steps] == ["default", "magazines", "magazines > staff"]


def test_missing_field_never_matches_a_regex() -> None:
    assert evaluate(LIBRARY, {"kind": "magazine"}).values["loan_weeks"] == 1


def test_missing_field_does_not_count_as_match_not_either() -> None:
    rules = loads("""
rules:
  - name: not staff
    when: {borrower: {match_not: ["^staff-"]}}
    apply: {flag: true}
""")
    assert evaluate(rules, {"borrower": "reader-1"}).values == {"flag": True}
    assert evaluate(rules, {}).values == {}


def test_include_and_exclude_compare_values_as_they_are() -> None:
    rules = loads("""
rules:
  - name: old shelves
    when: {shelf: {include: [1, 2, 3], exclude: [2]}}
    apply: {old: true}
""")
    assert evaluate(rules, {"shelf": 1}).values == {"old": True}
    assert evaluate(rules, {"shelf": 2}).values == {}
    assert evaluate(rules, {"shelf": "1"}).values == {}


def test_several_conditions_must_all_hold() -> None:
    rules = loads("""
rules:
  - name: rare staff magazines
    when:
      kind: magazine
      borrower: {match: ["^staff-"]}
    apply: {rare: true}
""")
    assert evaluate(rules, {"kind": "magazine", "borrower": "staff-1"}).values == {"rare": True}
    assert evaluate(rules, {"kind": "magazine", "borrower": "reader-1"}).values == {}


def test_regex_conditions_work_on_non_text_values() -> None:
    rules = loads("""
rules:
  - name: two-digit years
    when: {year: {match: ["^19"]}}
    apply: {century: 20}
""")
    assert evaluate(rules, {"year": 1987}).values == {"century": 20}


def test_apply_returns_new_rows_and_leaves_input_untouched() -> None:
    rows: list[Row] = [{"kind": "novel"}, {"kind": "reference", "title": "Atlas"}]
    out  = apply(LIBRARY, rows)
    assert out == [
        {"kind": "novel", "loan_weeks": 3, "renewable": True},
        {"kind": "reference", "title": "Atlas", "loan_weeks": 0, "renewable": False},
    ]
    assert rows == [{"kind": "novel"}, {"kind": "reference", "title": "Atlas"}]


def test_explain_shows_every_step_and_marks_overridden_values() -> None:
    text = explain(LIBRARY, {"kind": "magazine", "borrower": "staff-1"})
    assert text.splitlines() == [
        "default            loan_weeks = 3     (overridden)",
        "default            renewable = True",
        "magazines          loan_weeks = 1     (overridden)",
        "magazines > staff  loan_weeks = 4",
    ]


def test_explain_with_no_matching_rule() -> None:
    rules = loads("rules: [{name: comics, when: {kind: comic}, apply: {x: 1}}]")
    assert explain(rules, {"kind": "novel"}) == "no rule selected this row"
