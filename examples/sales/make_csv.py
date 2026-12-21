"""Build examples/sales/orders.csv: 600 made-up orders of a small online shop.

Usage: python examples/sales/make_csv.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCTS = {
    "Keyboards": [("Mechanical keyboard", 89.0), ("Compact keyboard", 49.0)],
    "Mice": [("Wireless mouse", 29.0), ("Gaming mouse", 59.0)],
    "Monitors": [("27-inch monitor", 279.0), ("24-inch monitor", 169.0)],
    "Cables": [("USB-C cable", 12.0), ("HDMI cable", 9.0)],
}
REGIONS = ["North", "South", "Center", "Online"]
CHANNELS = ["Web", "Marketplace", "Store"]


def main() -> None:
    rng = random.Random(42)
    start = date(2026, 1, 1)
    rows = []
    for i in range(600):
        category = rng.choices(list(PRODUCTS), weights=[3, 4, 2, 5])[0]
        product, price = rng.choice(PRODUCTS[category])
        units = rng.choices([1, 2, 3, 4, 5], weights=[50, 25, 12, 8, 5])[0]
        discount = rng.choice([0, 0, 0, 0.05, 0.1, 0.15])
        rows.append(
            {
                "Order ID": f"SO-{10_000 + i}",
                "Date": (start + timedelta(days=rng.randrange(365))).isoformat(),
                "Region": rng.choices(REGIONS, weights=[3, 2, 4, 5])[0],
                "Channel": rng.choices(CHANNELS, weights=[5, 3, 2])[0],
                "Category": category,
                "Product": product,
                "Units": units,
                "Discount": discount,
                "Revenue": round(units * price * (1 - discount), 2),
            }
        )
    rows.sort(key=lambda r: r["Date"])
    with (HERE / "orders.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {HERE / 'orders.csv'}")


if __name__ == "__main__":
    main()
