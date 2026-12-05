"""Write `datasets.csv`, the made-up table the example notebook runs on.

One row per dataset stored on a data platform: who it belongs to, which product produced it,
whether it is raw or a summary, and how many GB it adds each month. Seeded, so the file comes
out the same every time.

    uv run python examples/make_datasets.py"""

import csv
import random
from pathlib import Path

ROWS      = 2400
CUSTOMERS = {"alpha-labs": 5, "beta-fab": 4, "delta-chips": 3, "gamma-wafers": 2, "epsilon-optics": 3, "zeta-sensors": 2}
PRODUCTS  = ["x100", "x200", "x300"]


def main() -> None:
    rng  = random.Random(7)
    path = Path(__file__).with_name("datasets.csv")

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["dataset", "customer", "product", "kind", "gb_per_month"])
        for i in range(ROWS):
            customer = rng.choices(list(CUSTOMERS), weights=list(CUSTOMERS.values()))[0]

            # One dataset in five comes from a debug build of the product.
            product = rng.choice(PRODUCTS)
            if rng.random() < 0.2:
                product += "-dbg"

            # Raw data is rarer but much bigger than summaries, debug builds produce less.
            kind = "raw" if rng.random() < 0.3 else "summary"
            gb   = rng.lognormvariate(3.5 if kind == "raw" else 1.0, 0.8)
            if product.endswith("-dbg"):
                gb /= 2

            writer.writerow([f"ds-{i:05d}", customer, product, kind, round(gb, 1)])


if __name__ == "__main__":
    main()
