"""rulecascade: nested rules that set values on table rows, from general to specific."""

from importlib.metadata import version

from rulecascade.engine import Outcome, Step, apply, evaluate, explain
from rulecascade.model import Condition, Row, Rule, RuleError, RuleSet, load, loads

__version__: str = version("rulecascade")

__all__ = [
    "Condition",
    "Outcome",
    "Row",
    "Rule",
    "RuleError",
    "RuleSet",
    "Step",
    "__version__",
    "apply",
    "evaluate",
    "explain",
    "load",
    "loads",
]
