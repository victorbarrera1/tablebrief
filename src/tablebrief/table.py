"""Read CSV and Excel files into typed columns."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

NUMBER = re.compile(
    r"^\s*\(?[-+−]?\s*[$€£¥]?\s*[-+−]?\d[\d.,' ]*\)?\s*(%|[kKmM]|mm|MM)?\s*(USD|CLP|EUR|UF)?\s*$"
)
DATE_PATTERNS = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?"), "%Y-%m-%d"),
    (re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$"), "dmy/"),
    (re.compile(r"^\d{1,2}-\d{1,2}-\d{4}$"), "dmy-"),
    (re.compile(r"^\d{4}/\d{2}/\d{2}$"), "%Y/%m/%d"),
]
MISSING = {"", "na", "n/a", "nan", "null", "none", "-", "—", "#n/a", "s/i"}


@dataclass
class Column:
    name: str
    raw: list[str]
    kind: str = "text"  # number, date, category, id, text, bool
    values: list = field(default_factory=list)  # parsed values (None when missing)

    @property
    def present(self) -> list:
        return [v for v in self.values if v is not None]


@dataclass
class Table:
    name: str
    columns: list[Column]
    rows: int
    header: bool = True

    def column(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name == name), None)


def _decimal_mark(samples: list[str]) -> str:
    """Guess if a column writes 1,234.5 or 1.234,5."""
    comma = dot = 0
    for s in samples:
        s = s.strip()
        if re.search(r"\d,\d{1,2}(\D*)$", s) or re.search(r"\.\d{3},", s):
            comma += 1
        elif re.search(r"\d\.\d{1,2}(\D*)$", s) or re.search(r",\d{3}\.", s):
            dot += 1
    return "," if comma > dot else "."


def parse_number(text: str, decimal: str = ".") -> float | None:
    s = str(text).strip()
    if not s or s.lower() in MISSING or not NUMBER.match(s):
        return None
    negative = s.startswith("(") and s.endswith(")") or "-" in s[:3] or "−" in s[:3]
    unit = re.search(r"(%|[kKmM]|mm|MM)\s*(USD|CLP|EUR|UF)?\s*$", s)
    digits = re.sub(r"[^\d.,]", "", s)
    if decimal == ",":
        digits = digits.replace(".", "").replace(",", ".")
    else:
        digits = digits.replace(",", "")
    if digits.count(".") > 1:
        digits = digits.replace(".", "")
    try:
        value = float(digits)
    except ValueError:
        return None
    if unit:
        u = unit.group(1)
        if u in ("k", "K"):
            value *= 1_000
        elif u in ("m", "M", "mm", "MM"):
            value *= 1_000_000
    return -value if negative else value


def parse_date(text: str, day_first: bool = True) -> date | None:
    s = str(text).strip()
    for pattern, fmt in DATE_PATTERNS:
        if not pattern.match(s):
            continue
        try:
            if fmt.startswith("dmy"):
                sep = fmt[-1]
                a, b, y = (int(p) for p in s.split(sep))
                d, m = (a, b) if day_first or b > 12 else (b, a)
                if m > 12:
                    d, m = m, d
                return date(y, m, d)
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            return None
    return None


def _infer(column: Column, rows: int) -> None:
    raw = [r if r is not None else "" for r in column.raw]
    filled = [r for r in raw if str(r).strip().lower() not in MISSING]
    if not filled:
        column.kind, column.values = "text", [None] * len(raw)
        return
    # native Excel values
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in filled):
        column.kind = "number"
        column.values = [float(v) if isinstance(v, (int, float)) else None for v in raw]
    elif all(isinstance(v, (date, datetime)) for v in filled):
        column.kind = "date"
        column.values = [
            v.date() if isinstance(v, datetime) else (v if isinstance(v, date) else None) for v in raw
        ]
    else:
        text = [str(v).strip() for v in raw]
        sample = [t for t in text if t.lower() not in MISSING]
        mark = _decimal_mark(sample[:500])
        numbers = [parse_number(t, mark) for t in text]
        parsed = sum(
            1 for n, t in zip(numbers, text, strict=True) if n is not None and t.lower() not in MISSING
        )
        if parsed >= 0.95 * len(sample):
            column.kind, column.values = "number", numbers
        else:
            day_first = not any(
                re.match(r"^\d{1,2}/(\d{1,2})/", t) and int(t.split("/")[1]) > 12 for t in sample[:500]
            )
            dates = [parse_date(t, day_first) if t.lower() not in MISSING else None for t in text]
            if sum(1 for d in dates if d) >= 0.95 * len(sample):
                column.kind, column.values = "date", dates
            else:
                lowered = {t.lower() for t in sample}
                if (
                    lowered <= {"true", "false", "yes", "no", "si", "sí", "y", "n", "0", "1"}
                    and len(lowered) <= 2
                ):
                    column.kind = "bool"
                column.values = [t if t.lower() not in MISSING else None for t in text]
    if column.kind in ("text", "number"):
        unique = len(set(v for v in column.values if v is not None))
        present = sum(1 for v in column.values if v is not None)
        name = column.name.lower()
        id_like = re.search(
            r"(^|[^a-z])(id|code|codigo|código|sku|rut|zip|postal|phone|telefono)([^a-z]|$)", name
        )
        if column.kind == "number" and (
            id_like
            or (
                unique == present
                and present > 20
                and all(float(v).is_integer() for v in column.present[:200])
                and re.search(r"(id|num|no\.?$|#)", name)
            )
        ):
            column.kind = "id"
            column.values = [None if v is None else str(int(v)) for v in column.values]
        elif column.kind == "text":
            if (unique == present and present > 20) or (id_like and unique > 20):
                column.kind = "id"
            elif unique <= 3 or (unique <= present * 0.5 and unique <= max(12, min(50, present * 0.05))):
                column.kind = "category"


def _looks_like_header(first: list, second: list | None) -> bool:
    if not first or any(v is None or str(v).strip() == "" for v in first):
        return False
    if any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in first):
        return False
    if any(parse_number(str(v)) is not None or parse_date(str(v)) is not None for v in first):
        return False
    if second is None:
        return True
    # a header row is all text while some value in the next row is a number or a date
    return any(
        isinstance(v, (int, float, date))
        or parse_number(str(v)) is not None
        or parse_date(str(v)) is not None
        for v in second
    ) or len(set(map(str, first))) == len(first)


def from_rows(rows: list[list], name: str = "table", header: bool | None = None) -> Table:
    rows = [r for r in rows if any(str(v).strip() for v in r if v is not None)]
    if not rows:
        return Table(name, [], 0)
    width = max(len(r) for r in rows)
    rows = [list(r) + [None] * (width - len(r)) for r in rows]
    has_header = _looks_like_header(rows[0], rows[1] if len(rows) > 1 else None) if header is None else header
    if has_header:
        names = [
            str(v).strip() if v is not None and str(v).strip() else f"column_{i + 1}"
            for i, v in enumerate(rows[0])
        ]
        body = rows[1:]
    else:
        names = [f"column_{i + 1}" for i in range(width)]
        body = rows
    seen: dict[str, int] = {}
    for i, n in enumerate(names):
        if n in seen:
            seen[n] += 1
            names[i] = f"{n}_{seen[n]}"
        else:
            seen[n] = 1
    columns = [Column(n, [r[i] for r in body]) for i, n in enumerate(names)]
    for column in columns:
        _infer(column, len(body))
    return Table(name, columns, len(body), has_header)


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def read_csv(path: Path, header: bool | None = None) -> Table:
    text = _read_text(path)
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return from_rows(rows, path.name, header)


def sheet_names(path: Path) -> list[str]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        return list(workbook.sheetnames)
    finally:
        workbook.close()


def read_excel(path: Path, sheet: str | None = None, header: bool | None = None) -> Table:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = workbook[sheet] if sheet else workbook.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        title = ws.title
    finally:
        workbook.close()
    return from_rows(rows, f"{path.name} [{title}]", header)


def load(path: str | Path, sheet: str | None = None, header: bool | None = None) -> Table:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        return read_excel(path, sheet, header)
    return read_csv(path, header)
