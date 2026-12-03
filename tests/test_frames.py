"""The same library policy, applied to pandas and polars tables."""

import pandas as pd
import polars as pl

from rulecascade import loads
from rulecascade.frames import apply_pandas, apply_polars

RULES = loads("""
rules:
  - name: default
    apply: {loan_weeks: 3}
  - name: magazines
    when: {kind: magazine}
    apply: {loan_weeks: 1}
  - name: reference
    when: {kind: reference}
    apply: {loan_weeks: 0, note: reading room only}
""")

KINDS = ["novel", "magazine", "reference"]


def test_pandas_gets_one_column_per_decided_field() -> None:
    books  = pd.DataFrame({"title": ["A", "B", "C"], "kind": KINDS})
    result = apply_pandas(RULES, books)

    assert result["loan_weeks"].tolist() == [3, 1, 0]
    assert result["note"].isna().tolist() == [True, True, False]       # pandas' own missing value
    assert result["note"].iloc[2] == "reading room only"
    assert list(result.columns) == ["title", "kind", "loan_weeks", "note"]
    assert list(books.columns) == ["title", "kind"]          # input untouched


def test_pandas_keeps_the_index_and_numeric_types() -> None:
    books  = pd.DataFrame({"kind": KINDS}, index=[10, 20, 30])
    result = apply_pandas(RULES, books)
    assert result.index.tolist() == [10, 20, 30]
    assert result["loan_weeks"].dtype.kind == "i"


def test_pandas_trail_names_the_deciding_rule() -> None:
    result = apply_pandas(RULES, pd.DataFrame({"kind": KINDS}), trail=True)
    assert result["loan_weeks__rule"].tolist() == ["default", "magazines", "reference"]
    assert result["note__rule"].isna().tolist() == [True, True, False]
    assert result["note__rule"].iloc[2] == "reference"


def test_polars_gets_the_same_columns() -> None:
    books  = pl.DataFrame({"title": ["A", "B", "C"], "kind": KINDS})
    result = apply_polars(RULES, books, trail=True)

    assert result["loan_weeks"].to_list() == [3, 1, 0]
    assert result["note"].to_list() == [None, None, "reading room only"]
    assert result["loan_weeks__rule"].to_list() == ["default", "magazines", "reference"]
    assert result.columns == ["title", "kind", "loan_weeks", "loan_weeks__rule", "note", "note__rule"]
