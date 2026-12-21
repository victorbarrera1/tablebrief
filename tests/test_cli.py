import json

import pytest
from openpyxl import Workbook

from tablebrief.cli import main

CSV = "Region,Sales,Discount\nNorth,1200,0.1\nNorth,800,0.2\nSouth,3000,0\nSouth,500,0.3\nEast,1500,0.1\n"


@pytest.fixture
def files(tmp_path):
    data = tmp_path / "sales.csv"
    data.write_text(CSV)
    answer = tmp_path / "answer.md"
    answer.write_text("Total sales were $7,000. North sold $2,500.\n")
    return data, answer


def test_brief(capsys, files):
    assert main(["brief", str(files[0])]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("# Table: sales.csv")
    assert "- **Sales** by **Region**: South: 3,500 (2 rows)" in captured.out
    assert "tokens" in captured.err


def test_check_text_and_exit_code(capsys, files):
    assert main(["check", str(files[0]), str(files[1])]) == 1
    out = capsys.readouterr().out
    assert "✓ $7,000  = sum of Sales" in out
    assert "✗ $2,500  sum of Sales where Region = North is 2,000" in out
    assert out.rstrip().endswith("2 numbers: 1 match the data, 0 close, 1 wrong, 0 not found")


def test_check_json_and_stdin(capsys, files, monkeypatch):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("Total sales were $7,000."))
    assert main(["check", str(files[0]), "-", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["verdict"] == "verified" and data[0]["actual"] == 7000


def test_excel_sheets(capsys, tmp_path):
    wb = Workbook()
    wb.active.title = "Ventas"
    wb.active.append(["Producto", "Monto"])
    wb.active.append(["A", 10])
    wb.create_sheet("Notas")
    path = tmp_path / "libro.xlsx"
    wb.save(path)
    assert main(["sheets", str(path)]) == 0
    assert capsys.readouterr().out.split() == ["Ventas", "Notas"]
    assert main(["brief", str(path), "--sheet", "Nope"]) == 2


def test_missing_file(capsys):
    assert main(["brief", "nope.csv"]) == 2
