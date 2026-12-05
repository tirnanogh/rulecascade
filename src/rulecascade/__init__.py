"""rulecascade: nested rules that set values on table rows, from general to specific."""

from importlib.metadata import version

from rulecascade.engine import apply
from rulecascade.model import Condition, Rule, RuleError, RuleSet, load, loads

__version__: str = version("rulecascade")

__all__ = [
    "Condition",
    "Rule",
    "RuleError",
    "RuleSet",
    "__version__",
    "apply",
    "load",
    "loads",
]
