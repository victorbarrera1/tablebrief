from datetime import date

from openpyxl import Workbook

from tablebrief.table import from_rows, load, parse_date, parse_number


def test_parse_number_formats():
    assert parse_number("$1,234.50") == 1234.5
    assert parse_number("1.234,50", decimal=",") == 1234.5
    assert parse_number("(200)") == -200
    assert parse_number("12%") == 12
    assert parse_number("3k") == 3000
    assert parse_number("n/a") is None
    assert parse_number("abc") is None


def test_parse_date_day_first_and_iso():
    assert parse_date("2026-03-05") == date(2026, 3, 5)
    assert parse_date("05/03/2026") == date(2026, 3, 5)
    assert parse_date("05/03/2026", day_first=False) == date(2026, 5, 3)
    assert parse_date("12/31/2026") == date(2026, 12, 31)
    assert parse_date("31/31/2026") is None


def test_types_and_header():
    rows = [["Region", "Sales", "Date", "Order ID"]] + [
        [r, f"{i * 10}.5", f"2026-01-{i % 28 + 1:02d}", f"A-{i}"]
        for i, r in enumerate(["North", "South"] * 15)
    ]
    table = from_rows(rows)
    kinds = {c.name: c.kind for c in table.columns}
    assert kinds == {"Region": "category", "Sales": "number", "Date": "date", "Order ID": "id"}
    assert table.rows == 30 and table.header


def test_headerless_file_gets_numbered_columns():
    table = from_rows([["North", 10, "x"], ["South", 20, "y"]])
    assert not table.header and [c.name for c in table.columns] == ["column_1", "column_2", "column_3"]


def test_csv_with_semicolons_and_decimal_comma(tmp_path):
    path = tmp_path / "ventas.csv"
    path.write_text("Región;Monto\nNorte;1.234,50\nSur;99,90\nNorte;10,00\n", encoding="latin-1")
    table = load(path)
    monto = table.column("Monto")
    assert monto.kind == "number" and monto.values == [1234.5, 99.9, 10.0]
    assert table.column("Región").present == ["Norte", "Sur", "Norte"]


def test_excel(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Q1"
    ws.append(["Product", "Units", "Price"])
    ws.append(["Pen", 10, 1.5])
    ws.append(["Pad", 4, 3.25])
    wb.create_sheet("Other").append(["x"])
    path = tmp_path / "book.xlsx"
    wb.save(path)
    table = load(path)
    assert table.name == "book.xlsx [Q1]"
    assert table.column("Units").kind == "number" and table.column("Units").values == [10.0, 4.0]
    assert load(path, sheet="Other").rows == 0


def test_duplicate_header_names():
    table = from_rows([["a", "a"], ["x", 1], ["y", 2]])
    assert [c.name for c in table.columns] == ["a", "a_2"]
