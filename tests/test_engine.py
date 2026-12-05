"""How rules decide values: a small library loan policy, built inside each test."""

import logging

import pandas as pd
import pytest

from rulecascade import apply, loads

LIBRARY = loads("""
rules:
  - name: default
    apply:
      loan_weeks: 3
      renewable: true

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

  - name: reference
    when:
      kind:
        include:
          - reference
    apply:
      loan_weeks: 0
      renewable: false
""")


def books(**columns: list[object]) -> pd.DataFrame:
    return pd.DataFrame(columns)


def test_default_rule_applies_to_every_row() -> None:
    result = apply(LIBRARY, books(kind=["novel", "atlas"]))
    assert result["loan_weeks"].tolist() == [3, 3]
    assert result["renewable"].tolist() == [True, True]


def test_later_rule_overrides_earlier_one() -> None:
    result = apply(LIBRARY, books(kind=["reference"]), trail=True)
    assert result.iloc[0].to_dict() == {
        "kind":             "reference",
        "loan_weeks":       0,
        "loan_weeks__rule": "reference",
        "renewable":        False,
        "renewable__rule":  "reference",
    }


def test_child_rule_overrides_its_parent_only_for_rows_it_selects() -> None:
    result = apply(LIBRARY, books(kind=["magazine", "magazine"], borrower=["staff-12", "reader-7"]))
    assert result["loan_weeks"].tolist() == [4, 1]


def test_child_rule_never_sees_rows_its_parent_rejected() -> None:
    """`staff` would match this borrower, but the book is not a magazine."""
    result = apply(LIBRARY, books(kind=["novel"], borrower=["staff-12"]), trail=True)
    assert result["loan_weeks"].tolist() == [3]
    assert result["loan_weeks__rule"].tolist() == ["default"]


def test_values_not_touched_by_a_rule_keep_the_earlier_decision() -> None:
    result = apply(LIBRARY, books(kind=["comic"]), trail=True)
    assert result["loan_weeks__rule"].tolist() == ["magazines"]
    assert result["renewable__rule"].tolist() == ["default"]


def test_deciding_rule_is_named_by_its_full_path() -> None:
    result = apply(LIBRARY, books(kind=["magazine"], borrower=["staff-1"]), trail=True)
    assert result["loan_weeks__rule"].tolist() == ["magazines|staff"]


def test_trail_column_sits_next_to_its_value() -> None:
    result = apply(LIBRARY, books(kind=["novel"]), trail=True)
    assert list(result.columns) == ["kind", "loan_weeks", "loan_weeks__rule", "renewable", "renewable__rule"]


def test_missing_value_never_matches_a_regex() -> None:
    result = apply(LIBRARY, books(kind=["magazine"], borrower=[None]))
    assert result["loan_weeks"].tolist() == [1]


def test_missing_column_counts_as_empty() -> None:
    result = apply(LIBRARY, books(kind=["magazine"]))
    assert result["loan_weeks"].tolist() == [1]


def test_missing_value_does_not_count_as_match_not_either() -> None:
    rules = loads("""
rules:
  - name: not staff
    when:
      borrower:
        match_not:
          - "^staff-"
    apply:
      flag: true
""")
    result = apply(rules, books(borrower=["reader-1", "staff-2", None]))
    assert result["flag"].tolist() == [True, None, None]


def test_include_and_exclude_compare_values_as_they_are() -> None:
    rules = loads("""
rules:
  - name: old shelves
    when:
      shelf:
        include:
          - 1
          - 2
          - 3
        exclude:
          - 2
    apply:
      old: true
""")
    result = apply(rules, books(shelf=[1, 2, "1"]))
    assert result["old"].tolist() == [True, None, None]


def test_several_conditions_must_all_hold() -> None:
    rules = loads("""
rules:
  - name: rare staff magazines
    when:
      kind:
        include:
          - magazine
      borrower:
        match:
          - "^staff-"
    apply:
      rare: true
""")
    result = apply(rules, books(kind=["magazine", "magazine", "novel"], borrower=["staff-1", "reader-1", "staff-2"]))
    assert result["rare"].tolist() == [True, None, None]


def test_regex_conditions_work_on_non_text_values() -> None:
    rules = loads("""
rules:
  - name: twentieth century
    when:
      year:
        match:
          - "^19"
    apply:
      century: 20
""")
    result = apply(rules, books(year=[1987, 2003]))
    assert result["century"].iloc[0] == 20
    assert pd.isna(result["century"].iloc[1])


def test_a_value_set_by_a_rule_never_feeds_a_later_rule() -> None:
    """Conditions read the frame as it came in, so rules don't chain."""
    rules = loads("""
rules:
  - name: everything is a magazine
    apply:
      kind: magazine
  - name: magazines
    when:
      kind:
        include:
          - magazine
    apply:
      loan_weeks: 1
""")
    result = apply(rules, books(kind=["novel"]))
    assert result["kind"].tolist() == ["magazine"]
    assert result["loan_weeks"].isna().all()


def test_with_chain_a_rule_can_use_a_label_an_earlier_rule_set() -> None:
    """Name a group once, then use the name: the list of kinds isn't repeated."""
    rules = loads("""
chain: true
rules:
  - name: periodicals
    when:
      kind:
        include:
          - magazine
          - comic
    apply:
      shelf: periodicals
  - name: short loans
    when:
      shelf:
        include:
          - periodicals
    apply:
      loan_weeks: 1
""")
    result = apply(rules, books(kind=["comic", "novel"]))
    assert result["shelf"].iloc[0] == "periodicals"
    assert result["loan_weeks"].iloc[0] == 1
    assert result[["shelf", "loan_weeks"]].iloc[1].isna().all()


def test_with_chain_a_row_keeps_its_own_value_until_a_rule_changes_it() -> None:
    """Chaining reads the frame's own column for rows no rule touched yet."""
    rules = loads("""
chain: true
rules:
  - name: comics are magazines
    when:
      kind:
        include:
          - comic
    apply:
      kind: magazine
  - name: magazines
    when:
      kind:
        include:
          - magazine
    apply:
      loan_weeks: 1
""")
    result = apply(rules, books(kind=["comic", "magazine", "novel"]))
    assert result["loan_weeks"].tolist()[:2] == [1, 1]
    assert pd.isna(result["loan_weeks"].tolist()[2])


def test_a_rule_can_overwrite_a_column_the_frame_already_has() -> None:
    """Rows the rule doesn't pick keep their own value."""
    rules = loads("""
rules:
  - name: comics are magazines
    when:
      kind:
        include:
          - comic
    apply:
      kind: magazine
""")
    result = apply(rules, books(kind=["comic", "novel"]))
    assert result["kind"].tolist() == ["magazine", "novel"]


def test_columns_come_from_the_rules_even_when_no_row_is_picked() -> None:
    """The columns you get depend on the rules only, not on the data."""
    result = apply(LIBRARY, books(kind=["novel"]))
    assert list(result.columns) == ["kind", "loan_weeks", "renewable"]


def test_returns_a_copy_and_keeps_index_and_types() -> None:
    frame  = books(title=["A", "B", "C"], kind=["novel", "magazine", "reference"])
    frame.index = pd.Index([10, 10, 30])          # even a repeated label
    result = apply(LIBRARY, frame)

    assert result["loan_weeks"].tolist() == [3, 1, 0]
    assert result["loan_weeks"].dtype.kind == "i"         # 3 stays an int
    assert result.index.tolist() == [10, 10, 30]
    assert list(frame.columns) == ["title", "kind"]        # input untouched


def test_each_rule_logs_how_many_rows_it_picked(caplog: pytest.LogCaptureFixture) -> None:
    """Following the cascade in the log: each child only counts rows its parent picked."""
    frame = books(kind=["novel", "magazine", "comic"], borrower=[None, "staff-1", "reader-2"])
    with caplog.at_level(logging.DEBUG, logger="rulecascade"):
        apply(LIBRARY, frame)
    assert caplog.messages == [
        "default picked 3 of 3 rows",
        "magazines picked 2 of 3 rows",
        "magazines|staff picked 1 of 2 rows",
        "reference picked 0 of 3 rows",
    ]
