"""Running rules on DataFrames (pandas or polars), as thin layers over the row engine.

Each table is turned into plain rows, the rules run on them exactly as on any other rows, and the
decided values come back as columns. With `trail=True`, every decided column also gets a
`<column>__rule` column naming the rule that set it: the audit trail, inside the table.

    from rulecascade.frames import apply_pandas
    datasets = apply_pandas(rules, datasets, trail=True)

pandas and polars are optional: install the `pandas` or `polars` extra."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

from rulecascade.engine import Outcome, evaluate
from rulecascade.model import Row, RuleSet

if TYPE_CHECKING:
    import pandas as pd
    import polars as pl

TRAIL_SUFFIX = "__rule"


def apply_pandas(ruleset: RuleSet, frame: "pd.DataFrame", trail: bool = False) -> "pd.DataFrame":
    """A copy of `frame` with the values the rules decided as columns. Rows no rule touched are missing (NaN/None)."""

    import pandas as pd

    rows     = [{str(key): value for key, value in row.items()} for row in frame.to_dict("records")]
    columns  = _decided_columns(ruleset, rows, trail)
    result   = frame.copy()
    for name, values in columns.items():
        result[name] = pd.Series(values, index=frame.index, dtype="object").infer_objects()
    return result


def apply_polars(ruleset: RuleSet, frame: "pl.DataFrame", trail: bool = False) -> "pl.DataFrame":
    """A copy of `frame` with the values the rules decided as columns. Rows no rule touched get null."""

    import polars as pl

    columns = _decided_columns(ruleset, frame.to_dicts(), trail)
    return frame.with_columns([pl.Series(name, values, strict=False) for name, values in columns.items()])


def _decided_columns(ruleset: RuleSet, rows: Sequence[Row], trail: bool) -> dict[str, list[object]]:
    """Column name -> one value per row, for every field any rule set, in the order fields first appear."""

    outcomes: list[Outcome] = [evaluate(ruleset, row) for row in rows]

    fields: dict[str, None] = {}          # an ordered set
    for outcome in outcomes:
        for field in outcome.values:
            fields[field] = None

    columns: dict[str, list[object]] = {}
    for field in fields:
        columns[field] = [outcome.values.get(field) for outcome in outcomes]
        if trail:
            columns[field + TRAIL_SUFFIX] = [outcome.decided_by.get(field) for outcome in outcomes]
    return columns
