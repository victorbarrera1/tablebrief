"""A compact, faithful profile of a table: what a chatbot needs instead of the whole file."""

from __future__ import annotations

import random
import re
import statistics
from collections import Counter

from tablebrief.table import Column, Table


def fmt(value: float) -> str:
    """Numbers as people write them: 1,234.5, 0.25, 1,200,000."""
    if value is None:
        return "—"
    if float(value).is_integer() and abs(value) < 1e15:
        return f"{int(value):,}"
    if abs(value) >= 100:
        return f"{value:,.2f}"
    return f"{value:,.4g}" if abs(value) < 1 else f"{value:,.2f}"


def numeric_stats(column: Column) -> dict:
    values = column.present
    if not values:
        return {}
    return {
        "sum": sum(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "min": min(values),
        "max": max(values),
        "count": len(values),
    }


def describe(column: Column, rows: int, top: int = 6) -> str:
    present = column.present
    missing = rows - len(present)
    gap = f", {missing:,} empty" if missing else ""
    if column.kind == "number":
        s = numeric_stats(column)
        if not s:
            return "number, all empty"
        return (
            f"number{gap}: sum {fmt(s['sum'])}, mean {fmt(s['mean'])}, median {fmt(s['median'])}, "
            f"min {fmt(s['min'])}, max {fmt(s['max'])}"
        )
    if column.kind == "date":
        if not present:
            return "date, all empty"
        return f"date{gap}: {min(present).isoformat()} to {max(present).isoformat()}, {len(set(present)):,} distinct days"
    counts = Counter(present)
    if column.kind in ("category", "bool"):
        parts = ", ".join(f"{k} ({v:,})" for k, v in counts.most_common(top))
        more = f", +{len(counts) - top} more" if len(counts) > top else ""
        noun = "value" if len(counts) == 1 else "values"
        return f"{len(counts)} {noun}{gap}: {parts}{more}"
    if column.kind == "id":
        dupes = len(present) - len(counts)
        return (
            f"identifier{gap}, {len(counts):,} distinct"
            + (f" ({dupes:,} repeated)" if dupes else "")
            + (f", e.g. {', '.join(map(str, list(counts)[:3]))}" if counts else "")
        )
    avg = statistics.fmean(len(str(v)) for v in present) if present else 0
    examples = ", ".join(f'"{str(v)[:40]}"' for v in list(counts)[:3])
    return f"text{gap}, {len(counts):,} distinct, ~{avg:.0f} chars, e.g. {examples}"


MONEY = re.compile(
    r"sales|revenue|amount|total|price|profit|cost|income|spend|value|qty|quantity|units|venta|monto|ingreso|"
    r"precio|costo|utilidad|ganancia|cantidad|importe|valor|gasto",
    re.I,
)


def main_numbers(table: Table) -> list[Column]:
    """Number columns that are worth adding up: amounts first, rates and ratios last."""

    def rank(column: Column) -> tuple[int, float]:
        values = column.present
        rate = bool(values) and max(abs(v) for v in values) <= 1.0
        keyword = bool(MONEY.search(column.name))
        return (0 if keyword and not rate else 1 if not rate else 2, -abs(sum(values)) if values else 0.0)

    return sorted((c for c in table.columns if c.kind == "number"), key=rank)


def group_totals(table: Table, limit_groups: int = 8) -> list[tuple[str, str, list[tuple[str, float, int]]]]:
    """Sum of each main number column by each small category column."""
    # adding up rates like a 0.15 discount means nothing, so only amounts are grouped
    numbers = [c for c in main_numbers(table) if c.present and max(abs(v) for v in c.present) > 1.0]
    categories = [
        c for c in table.columns if c.kind in ("category", "bool") and 2 <= len(set(c.present)) <= 15
    ]
    out = []
    for cat in categories[:4]:
        for num in numbers[:3]:
            sums: dict[str, float] = {}
            counts: Counter[str] = Counter()
            for key, value in zip(cat.values, num.values, strict=True):
                if key is None or value is None:
                    continue
                sums[key] = sums.get(key, 0.0) + value
                counts[key] += 1
            rows = sorted(((k, v, counts[k]) for k, v in sums.items()), key=lambda x: -x[1])[:limit_groups]
            out.append((cat.name, num.name, rows))
    return out


def _cell(column: Column, i: int) -> str:
    v = column.values[i]
    if v is None:
        return ""
    if column.kind == "number":
        return fmt(v)
    if column.kind == "date":
        return v.isoformat()
    return str(v).replace("|", "/")[:40]


def sample_rows(table: Table, count: int = 5, seed: int = 0) -> list[int]:
    if table.rows <= count:
        return list(range(table.rows))
    rng = random.Random(seed)
    head = [0, 1]
    rest = sorted(rng.sample(range(2, table.rows), max(0, count - len(head))))
    return head + rest


def brief(table: Table, rows: int = 5, groups: bool = True) -> str:
    out = [f"# Table: {table.name}", ""]
    out.append(
        f"{table.rows:,} rows × {len(table.columns)} columns."
        + ("" if table.header else " The file has no header row, so columns are numbered.")
    )
    out += ["", "## Columns", ""]
    for column in table.columns:
        out.append(f"- **{column.name}**: {describe(column, table.rows)}")
    if groups:
        totals = group_totals(table)
        if totals:
            out += ["", "## Totals by group", ""]
            for cat, num, data in totals:
                parts = "; ".join(f"{k}: {fmt(v)} ({n:,} {'row' if n == 1 else 'rows'})" for k, v, n in data)
                out.append(f"- **{num}** by **{cat}**: {parts}")
    if rows and table.rows:
        picked = sample_rows(table, rows)
        out += ["", f"## Sample rows ({len(picked)} of {table.rows:,})", ""]
        out.append("| row | " + " | ".join(c.name for c in table.columns) + " |")
        out.append("|---" * (len(table.columns) + 1) + "|")
        for i in picked:
            out.append(f"| {i + 1} | " + " | ".join(_cell(c, i) for c in table.columns) + " |")
    out += [
        "",
        "Exact figures above were computed from every row. If a question needs rows that are not shown,",
        "say which calculation you would run instead of guessing.",
    ]
    return "\n".join(out) + "\n"
