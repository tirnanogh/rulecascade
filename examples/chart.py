"""The chart at the end of the example notebook, kept out of it so the notebook reads as the policy and its effect."""

import matplotlib.pyplot as plt
import pandas as pd

COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#9b59d0", "#e0464e"]


def paths(rules, prefix=""):
    """Every rule path, in policy order, so each rule keeps its color when the policy changes."""

    for rule in rules:
        yield prefix + rule.name
        yield from paths(rule.rules, prefix + rule.name + "|")


def plot_cost(by_rule, rules):
    """Horizontal bars, one per customer, split by the rule that set the retention."""

    order = [path for path in paths(rules.rules) if path in by_rule.columns]
    table = by_rule.sort_values("total")

    # One stacked segment per rule, each starting where the previous one ended.
    fig, ax = plt.subplots(figsize=(9, 4.5))
    left    = pd.Series(0.0, index=table.index)
    for i, path in enumerate(order):
        ax.barh(table.index, table[path], left=left, height=0.6, color=COLORS[i], edgecolor="white", linewidth=2, label=path)
        left += table[path]

    # Total at the end of each bar.
    for customer, total in table["total"].items():
        ax.text(total, customer, f"  ${total:,.0f}", va="center", color="#191919", fontsize=9)

    ax.set_title("Monthly storage cost per customer", loc="left", color="#191919")
    ax.set_xlabel("$ per month (made-up prices)", color="#666666")
    ax.grid(axis="x", color="#e6e6e6")
    ax.set_axisbelow(True)
    ax.tick_params(colors="#666666", length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
    ax.legend(title="keep_months set by", frameon=False, loc="lower right")
    ax.set_xlim(0, table["total"].max() * 1.15)
    plt.tight_layout()
    plt.show()
