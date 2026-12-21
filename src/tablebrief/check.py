"""Check the numbers in an AI answer against the table they talk about."""

from __future__ import annotations

import re
import statistics
import unicodedata
from dataclasses import dataclass, field

from tablebrief.profile import fmt
from tablebrief.table import Column, Table

VERIFIED = "verified"
CLOSE = "close"
WRONG = "wrong"
UNVERIFIED = "unverified"

OPS = {
    "sum": r"total|sum|overall|combined|altogether|revenue|in all|suma|totales?|en total|ingresos",
    "mean": r"average|avg|mean|typical|per (row|order|item|person|customer|transaction)|promedio|media",
    "median": r"median|mediana",
    "max": r"highest|maximum|max|largest|biggest|top|most|peak|best|mayor|m[aá]ximo|m[aá]s alto",
    "min": r"lowest|minimum|min|smallest|least|worst|fewest|menor|m[ií]nimo|m[aá]s bajo",
    "count": r"number of|count|how many|rows|records|entries|orders|transactions|customers|times|"
    r"cantidad|n[uú]mero de|filas|registros|pedidos|veces",
    "share": r"share|percent|percentage|%|of (all|the total|total)|porcentaje|por ciento",
}
NUMBER_IN_TEXT = re.compile(
    r"(?<![\w.])(?P<sign>[-−])?(?P<cur>[$€£])?\s?(?P<num>\d{1,3}(?:[,.\s]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
    r"\s?(?P<unit>%|percent|por ciento|k\b|m\b|mm\b|million|millones|thousand|mil\b|bn|billion)?",
    re.I,
)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in text if not unicodedata.combining(ch)).lower()


@dataclass
class Claim:
    text: str  # the sentence
    raw: str  # the number as written
    value: float
    percent: bool
    decimals: int
    scale: float


@dataclass
class Result:
    claim: Claim
    verdict: str
    computation: str = ""
    actual: float | None = None
    candidates: list[str] = field(default_factory=list)


def _to_float(num: str) -> tuple[float, int]:
    s = num.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif re.fullmatch(r"\d+,\d{1,2}", s):
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    decimals = len(s.split(".")[1]) if "." in s else 0
    return float(s), decimals


def claims(answer: str) -> list[Claim]:
    out = []
    lines = [re.sub(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+", "", line) for line in answer.splitlines()]
    sentences = [s for line in lines for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z¿¡\d])", line)]
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        for m in NUMBER_IN_TEXT.finditer(sentence):
            value, decimals = _to_float(m.group("num"))
            if m.group("sign"):
                value = -value
            unit = (m.group("unit") or "").lower()
            after = sentence[m.end() : m.end() + 3]
            before = sentence[max(0, m.start() - 1) : m.start()]
            if re.match(r"\s*[/:-]\d", after) or before in ("/", ":") or re.match(r"[/-]\d", after):
                continue  # dates and times
            if not unit and not m.group("cur") and 1900 <= value <= 2100 and decimals == 0:
                continue  # years
            scale = 1.0
            if unit in ("k", "thousand", "mil"):
                scale = 1_000.0
            elif unit in ("m", "mm", "million", "millones"):
                scale = 1_000_000.0
            elif unit in ("bn", "billion"):
                scale = 1_000_000_000.0
            out.append(
                Claim(
                    text=sentence,
                    raw=m.group(0).strip(),
                    value=value * scale,
                    percent=unit in ("%", "percent", "por ciento"),
                    decimals=decimals,
                    scale=scale,
                )
            )
    return out


def matches(claim: Claim, actual: float) -> str | None:
    """VERIFIED if the claim is the actual value as rounded in the text, CLOSE within 5%."""
    if actual is None:
        return None
    step = (10**-claim.decimals) * claim.scale
    if abs(actual - claim.value) <= step / 2 + 1e-9 * max(1.0, abs(actual)):
        return VERIFIED
    # "about 4,800" for 4,827.77: rounding to the claimed significant figures
    if claim.decimals == 0 and claim.value and claim.scale == 1.0:
        zeros = len(str(int(claim.value))) - len(str(int(claim.value)).rstrip("0"))
        if zeros and abs(actual - claim.value) <= min((10**zeros) / 2, 0.01 * abs(claim.value)):
            return VERIFIED
    if actual and abs(actual - claim.value) / abs(actual) <= 0.05:
        return CLOSE
    return None


def _words(name: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", fold(name)) if len(w) >= 3]


def _mentions(sentence: str, name: str) -> float:
    """Share of the column name's words that the sentence uses (prefix match, so 'sales' fits 'sale')."""
    folded = fold(sentence)
    parts = _words(name)
    if not parts:
        return 0.0
    hits = sum(1 for p in parts if re.search(rf"\b{re.escape(p[:5])}", folded))
    return hits / len(parts)


SYNONYMS = {
    "female": r"wom[ae]n|females?|mujer(es)?|femenino",
    "male": r"(?<!fe)m[ae]n\b|males?|hombres?|masculino",
    "yes": r"\byes\b|\bs[ií]\b",
    "no": r"\bno\b|\bnon-",
}


def clause(sentence: str, raw: str) -> str:
    """The part of the sentence around one number: 'the average bill is $21.50'."""
    at = sentence.find(raw)
    if at < 0:
        return sentence
    pieces = re.split(r",\s+|;\s+|\s+(?:and|but|while|y|pero|mientras)\s+", sentence)
    pos = 0
    for piece in pieces:
        start = sentence.find(piece, pos)
        if start <= at < start + len(piece) + 1:
            return piece
        pos = start + len(piece)
    return sentence


def _filters(sentence: str, table: Table) -> list[tuple[Column, str]]:
    folded = " " + fold(sentence) + " "
    found = []
    for column in table.columns:
        if column.kind not in ("category", "bool"):
            continue
        values = set(column.present)
        if column.kind == "bool" and _mentions(sentence, column.name) >= 1:
            # "smokers" -> smoker = Yes, "non-smokers" -> smoker = No
            negative = re.search(
                rf"\b(non-?|no |not |sin |no )\s*{re.escape(_words(column.name)[0][:4])}", folded
            )
            want = {"no", "n", "false", "0"} if negative else {"yes", "y", "si", "sí", "true", "1"}
            match = next((v for v in values if fold(v) in want), None)
            if match is not None:
                found.append((column, match))
                continue
        for value in values:
            v = fold(value)
            pattern = rf"(?<![a-z0-9]){re.escape(v)}" + (r"(?![a-z0-9])" if len(v) < 3 else r"")
            synonym = SYNONYMS.get(v)
            if len(v) >= 2 and (re.search(pattern, folded) or (synonym and re.search(synonym, folded))):
                found.append((column, value))
    # keep the longest value per column ("Home Office" over "Office")
    best: dict[str, tuple[Column, str]] = {}
    for column, value in found:
        if column.name not in best or len(value) > len(best[column.name][1]):
            best[column.name] = (column, value)
    return list(best.values())


def _rows(table: Table, filters: list[tuple[Column, str]]) -> list[int]:
    return [i for i in range(table.rows) if all(c.values[i] == v for c, v in filters)]


def _compute(op: str, column: Column | None, rows: list[int], table: Table, filters) -> float | None:
    if op == "count":
        return float(len(rows))
    if column is None:
        return None
    values = [column.values[i] for i in rows if column.values[i] is not None]
    if not values:
        return None
    if op == "sum":
        return float(sum(values))
    if op == "mean":
        return statistics.fmean(values)
    if op == "median":
        return float(statistics.median(values))
    if op == "max":
        return float(max(values))
    if op == "min":
        return float(min(values))
    if op == "share":
        total = sum(v for v in column.values if v is not None)
        return 100.0 * sum(values) / total if total else None
    return None


def _describe(op: str, column: Column | None, filters) -> str:
    where = " and ".join(f"{c.name} = {v}" for c, v in filters)
    what = {"count": "rows", "share": f"share of {column.name if column else ''} total"}.get(
        op, f"{op} of {column.name if column else ''}"
    )
    return what + (f" where {where}" if where else "")


def check_claim(claim: Claim, table: Table) -> Result:
    sentence = claim.text
    part = clause(sentence, claim.raw)
    folded = fold(part)
    numbers = [c for c in table.columns if c.kind == "number"]
    scored = sorted(
        ((max(_mentions(part, c.name), 0.5 * _mentions(sentence, c.name)), c) for c in numbers),
        key=lambda x: -x[0],
    )
    named = [c for score, c in scored if score > 0]
    near = _filters(part, table)
    wide = _filters(sentence, table)
    filters = near or wide
    ops = [op for op, pattern in OPS.items() if re.search(rf"\b({pattern})", folded)]
    if claim.percent:
        ops = ["share"] + [o for o in ops if o != "share"]
    elif "share" in ops:
        ops.remove("share")
    rows = _rows(table, filters)
    tried: list[tuple[str, float]] = []

    def attempt(op_list, columns, filt, rowset):
        for op in op_list:
            for column in columns if op != "count" else [None]:
                if op == "share" and not filt:
                    continue  # every column is 100% of itself
                actual = _compute(op, column, rowset, table, filt)
                if actual is None:
                    continue
                label = _describe(op, column, filt)
                if claim.percent and op != "share" and column is not None and column.present:
                    if max(abs(v) for v in column.present) <= 1.0:
                        actual *= 100  # rates stored as 0.15 are said as 15%
                        label += " (as %)"
                tried.append((label, actual))
                if claim.percent and op == "count" and table.rows:
                    actual = 100.0 * len(rowset) / table.rows
                    label = "share of rows" + (
                        " where " + " and ".join(f"{c.name} = {v}" for c, v in filt) if filt else ""
                    )
                    tried.append((label, actual))
                verdict = matches(claim, actual)
                if verdict:
                    return Result(claim, verdict, label, actual)
        return None

    # 1. what the sentence names: operation, column and filters (the clause's own filters first)
    specific_ops = ops or ["sum", "mean", "count", "max", "min", "median"]
    specific_cols = named or numbers
    found = attempt(specific_ops, specific_cols, filters, rows)
    if found and found.verdict == VERIFIED:
        return found
    if near and wide and wide != near:
        other = attempt(specific_ops, specific_cols, wide, _rows(table, wide))
        if other and other.verdict == VERIFIED:
            return other
    elif not near and wide:
        # "There are 10 orders, 4 of them from Business": the filter belongs to the other clause
        plain = attempt(specific_ops, specific_cols, [], list(range(table.rows)))
        if plain and plain.verdict == VERIFIED:
            return plain
    # 2. anything else that gives this number (maybe the AI used another column or no filter).
    # Small numbers like 3 or 8 match some average or median by chance, so they need a named computation.
    if abs(claim.value) < 100 and not claim.percent:
        if found:
            return found
        label, actual = tried[0] if tried and (named or ops) else (None, None)
        if label is not None and (named and ops):
            return Result(claim, WRONG, label, actual, [f"{lbl} = {fmt(a)}" for lbl, a in tried[:3]])
        return Result(claim, UNVERIFIED, candidates=[f"{lbl} = {fmt(a)}" for lbl, a in tried[:3]])
    broad = attempt(
        ["sum", "mean", "count", "max", "min", "median"] + (["share"] if claim.percent else []),
        numbers,
        filters,
        rows,
    )
    if broad and broad.verdict == VERIFIED:
        return broad
    if not filters:
        pass
    else:
        broad = (
            attempt(["sum", "mean", "count", "max", "min", "median"], numbers, [], list(range(table.rows)))
            or broad
        )
        if broad and broad.verdict == VERIFIED:
            broad.verdict = CLOSE  # right number, but for the whole table, not the group the sentence names
            broad.computation += " (whole table, not the group named)"
            return broad
    if found:
        return found
    if broad:
        return broad
    # 3. the sentence names a computation, and its result is different
    if (ops or named) and (named or ops == ["count"]) and tried:
        label, actual = tried[0]
        return Result(claim, WRONG, label, actual, [f"{lbl} = {fmt(a)}" for lbl, a in tried[:3]])
    # 4. a group is named but no column: compare with the main amount of that group
    if filters and not claim.percent:
        from tablebrief.profile import main_numbers

        main = main_numbers(table)
        if main:
            actual = _compute("sum", main[0], rows, table, filters)
            if actual and 0.5 <= claim.value / actual <= 2:
                return Result(claim, WRONG, _describe("sum", main[0], filters), actual)
    return Result(claim, UNVERIFIED, candidates=[f"{lbl} = {fmt(a)}" for lbl, a in tried[:3]])


def check(answer: str, table: Table) -> list[Result]:
    return [check_claim(c, table) for c in claims(answer)]
