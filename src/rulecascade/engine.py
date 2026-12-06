"""Running rules on a pandas DataFrame.

The rules run one at a time, in file order, on a set of rows. Each rule keeps the rows of its
parent that it selects, sets its values on them, and hands only those rows to its children. So a
later rule overrides an earlier one, and a child overrides its parent: specific beats general.

Conditions read the frame as it came in, so a value set by a rule never feeds another rule,
unless the file says `chain: true`. Then conditions read the values earlier rules set.

Each rule logs how many rows it picked, at debug level, under the `rulecascade` logger."""

import logging

import numpy as np
import numpy.typing as npt
import pandas as pd

from rulecascade.model import Columns, Positions, Rule, RuleSet

PATH_SEPARATOR = "|"
TRAIL_SUFFIX   = "__rule"

log = logging.getLogger("rulecascade")


def apply(ruleset: RuleSet, frame: pd.DataFrame, trail: bool = False) -> pd.DataFrame:
    """A copy of `frame` with the values the rules set, as columns. The input frame is not changed.

    With `trail`, each column set by the rules gets a `<column>__rule` column next to it, naming
    the rule that set each value by its full path, e.g. `long contracts|debug`. Rows no rule
    touched are left empty (NaN).

    Why separate columns, not writes into the frame: conditions must keep reading the input, so
    one rule's values can't change which rows another rule picks (unless the file asks to chain),
    and the caller's frame stays untouched."""

    # Run the cascade on every row, writing into separate columns. `np.arange` gives the
    # positions of all the rows, 0, 1, 2...
    columns: Columns = {}
    _cascade(ruleset.rules, frame, np.arange(len(frame)), "", columns, trail, ruleset.chain)

    # Add them to a copy of the frame. The Series takes the frame's index, so each value lands on
    # its own row, and `infer_objects` picks the narrowest type that fits (3 stays an int).
    result = frame.copy()
    for name, values in columns.items():
        result[name] = pd.Series(values, index=frame.index).infer_objects()
    return result


def _cascade(rules: tuple[Rule, ...], frame: pd.DataFrame, selected: Positions, parent: str,
             columns: Columns, trail: bool, chain: bool) -> None:
    """Rule by rule, in file order. `selected` holds the positions of the rows the parent picked.

    Why rule by rule on sets of rows: each rule only looks at its parent's rows, the way the
    policy reads. Why positions, not index labels: a repeated label would write to the wrong rows."""

    for rule in rules:
        path = f"{parent}{PATH_SEPARATOR}{rule.name}" if parent else rule.name

        # Keep the parent's rows that this rule selects. The mask has one True/False per
        # position in `selected`, and indexing with it keeps the positions where it's True.
        # When chaining, conditions also see the columns written so far.
        picked = selected[rule.mask(frame, selected, columns if chain else {})]
        log.debug("%s picked %d of %d rows", path, len(picked), len(selected))

        # Set its values on them, overriding earlier rules, and name the rule if asked.
        # Assigning through an array of positions writes all those rows at once.
        for name, value in rule.apply.items():
            _column(columns, name, frame)[picked] = value
            if trail:
                _column(columns, name + TRAIL_SUFFIX, frame)[picked] = path

        # Its children only see the rows it picked.
        _cascade(rule.rules, frame, picked, path, columns, trail, chain)


def _column(columns: Columns, name: str, frame: pd.DataFrame) -> npt.NDArray[np.object_]:
    """The column the rules write under `name`, created on first use.

    It starts from the frame's own column if there is one, so rows no rule picks keep their value."""

    if name not in columns:

        # A copy of the frame's column, so the frame isn't changed. Plain objects, so a rule can
        # write any value (text into a column of numbers, for instance).
        if name in frame.columns:
            columns[name] = frame[name].to_numpy(dtype=np.object_, copy=True)

        # A new column, empty (None) on every row.
        else:
            columns[name] = np.full(len(frame), None, dtype=np.object_)
    return columns[name]
