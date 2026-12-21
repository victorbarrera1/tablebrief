"""Command line interface: tablebrief brief | check | sheets."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from tablebrief import __version__
from tablebrief.check import CLOSE, UNVERIFIED, VERIFIED, WRONG, check
from tablebrief.profile import brief, fmt
from tablebrief.table import load, sheet_names

ICONS = {VERIFIED: "✓", CLOSE: "≈", WRONG: "✗", UNVERIFIED: "?"}
COLORS = {VERIFIED: "32", CLOSE: "33", WRONG: "31", UNVERIFIED: "90"}


def use_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return bool(os.environ.get("FORCE_COLOR")) or sys.stdout.isatty()


def paint(text: str, code: str, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _header(value: str | None) -> bool | None:
    return {"yes": True, "no": False}.get(value or "", None)


def cmd_brief(args) -> int:
    table = load(args.file, args.sheet, _header(args.header))
    text = brief(table, rows=args.rows, groups=not args.no_groups)
    sys.stdout.write(text)
    size = Path(args.file).stat().st_size
    print(
        f"tablebrief: {table.rows:,} rows, {len(table.columns)} columns; "
        f"brief is {len(text):,} characters (~{len(text) // 4:,} tokens) for a {size:,}-byte file",
        file=sys.stderr,
    )
    return 0


def cmd_check(args) -> int:
    table = load(args.file, args.sheet, _header(args.header))
    answer = sys.stdin.read() if args.answer == "-" else Path(args.answer).read_text(encoding="utf-8-sig")
    results = check(answer, table)
    if args.format == "json":
        data = [
            {
                "number": r.claim.raw,
                "sentence": r.claim.text,
                "verdict": r.verdict,
                "computation": r.computation or None,
                "actual": r.actual,
                "tried": r.candidates,
            }
            for r in results
        ]
        sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    else:
        color = use_color()
        for r in results:
            icon = paint(ICONS[r.verdict], COLORS[r.verdict], color)
            number = paint(r.claim.raw, "1", color)
            if r.verdict == VERIFIED:
                detail = paint(f"= {r.computation}", "90", color)
            elif r.verdict == CLOSE:
                detail = paint(f"≈ {r.computation} is {fmt(r.actual)}", "33", color)
            elif r.verdict == WRONG:
                detail = paint(f"{r.computation} is {fmt(r.actual)}", "31", color)
            else:
                detail = paint("no calculation on this table gives this number", "90", color)
            lines = [f"{icon} {number}  {detail}"]
            sentence = r.claim.text if len(r.claim.text) <= 110 else r.claim.text[:109] + "…"
            lines.append(paint(f"    “{sentence}”", "90", color))
            sys.stdout.write("\n".join(lines) + "\n")
        counts = {v: sum(1 for r in results if r.verdict == v) for v in (VERIFIED, CLOSE, WRONG, UNVERIFIED)}
        summary = (
            f"{len(results)} numbers: {counts[VERIFIED]} match the data, {counts[CLOSE]} close, "
            f"{counts[WRONG]} wrong, {counts[UNVERIFIED]} not found"
        )
        sys.stdout.write("\n" + paint(summary, "1", color) + "\n")
    fail = {v.strip() for v in args.fail_on.split(",") if v.strip()}
    return 1 if any(r.verdict in fail for r in results) else 0


def cmd_sheets(args) -> int:
    for name in sheet_names(Path(args.file)):
        print(name)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tablebrief",
        description="Give a chatbot a short profile of a spreadsheet, then check the numbers it answers.",
    )
    parser.add_argument("--version", action="version", version=f"tablebrief {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("file", help="a .csv, .tsv, .txt or .xlsx file")
        p.add_argument("--sheet", help="sheet name in an Excel file (default: the first one)")
        p.add_argument(
            "--header", choices=["auto", "yes", "no"], default="auto", help="is the first row a header?"
        )

    p = sub.add_parser("brief", help="print a compact profile to paste into a chatbot")
    common(p)
    p.add_argument("--rows", type=int, default=5, help="sample rows to include (default 5)")
    p.add_argument("--no-groups", action="store_true", help="leave out the totals by group")
    p.set_defaults(func=cmd_brief)

    p = sub.add_parser("check", help="check the numbers in an AI answer against the file")
    common(p)
    p.add_argument("answer", help="the answer as a text or Markdown file, or - for stdin")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument(
        "--fail-on", default="wrong", help="verdicts that make the exit code 1 (wrong, close, unverified)"
    )
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("sheets", help="list the sheets of an Excel file")
    p.add_argument("file")
    p.set_defaults(func=cmd_sheets)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as error:
        print(f"tablebrief: {error.filename}: file not found", file=sys.stderr)
        return 2
    except KeyError as error:
        print(f"tablebrief: no sheet named {error}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
