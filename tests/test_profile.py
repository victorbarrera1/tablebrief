from tablebrief.profile import brief, fmt, group_totals, main_numbers
from tablebrief.table import from_rows


def table():
    rows = [["Region", "Discount", "Sales", "Customer"]]
    data = [("North", 0.1, 100.0), ("South", 0.2, 250.5), ("North", 0.0, 49.5), ("East", 0.3, 1000.0)]
    for i, (r, d, s) in enumerate(data * 3):
        rows.append([r, d, s, f"Customer {i}"])
    return from_rows(rows, "sales.csv")


def test_fmt():
    assert fmt(1234.5) == "1,234.50"
    assert fmt(1200000) == "1,200,000"
    assert fmt(0.1507) == "0.1507"
    assert fmt(19.785) == "19.79"


def test_amounts_before_rates():
    assert [c.name for c in main_numbers(table())] == ["Sales", "Discount"]


def test_group_totals():
    totals = {(cat, num): rows for cat, num, rows in group_totals(table())}
    assert totals[("Region", "Sales")][0] == ("East", 3000.0, 3)
    assert ("North", 448.5, 6) in totals[("Region", "Sales")]
    assert all(cat != "Customer" for cat, _ in totals)  # every value once: not a group


def test_brief_has_columns_totals_and_samples():
    text = brief(table(), rows=3)
    assert text.startswith("# Table: sales.csv\n\n12 rows × 4 columns.")
    assert "- **Sales**: number: sum 4,200, mean 350, median 175.25, min 49.50, max 1,000" in text
    assert "- **Region**: 3 values: North (6), South (3), East (3)" in text
    assert (
        "- **Sales** by **Region**: East: 3,000 (3 rows); South: 751.50 (3 rows); North: 448.50 (6 rows)"
        in text
    )
    assert "## Sample rows (3 of 12)" in text
    assert len(text) < 2000


def test_brief_without_rows_or_groups():
    text = brief(table(), rows=0, groups=False)
    assert "Sample rows" not in text and "Totals by group" not in text
