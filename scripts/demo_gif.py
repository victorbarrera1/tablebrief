"""Record docs/demo.gif from the real output of tablebrief.

Usage:  python scripts/demo_gif.py      (needs tablebrief installed and Pillow)

Every command really runs inside examples/sales; the colored terminal output is
drawn frame by frame, so the GIF always shows what the current code prints.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples/sales"

DEMO = [
    ("# A 40 KB spreadsheet becomes a 3 KB brief you can paste into any chatbot", 0),
    ("tablebrief brief orders.csv --rows 0 | head -n 14", 6000),
    ("# The chatbot answered. Are its numbers in the data?", 0),
    ("tablebrief check orders.csv answer.md", 9000),
]

WIDTH, HEIGHT = 1180, 700
MARGIN, LINE, SIZE = 22, 22, 15
BG, FG, PROMPT, GRAY = (24, 26, 33), (230, 232, 238), (126, 211, 133), (140, 146, 160)
ANSI = {
    "31": (240, 113, 120),
    "32": (126, 211, 133),
    "33": (236, 196, 107),
    "34": (120, 160, 240),
    "35": (200, 150, 240),
    "36": (110, 200, 230),
    "90": (130, 136, 150),
}
FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consola.ttf",
]
ESCAPE = re.compile(r"\033\[([0-9;]*)m")

Span = tuple[str, tuple[int, int, int]]


def font() -> ImageFont.ImageFont:
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, SIZE)
    return ImageFont.load_default()


def spans(line: str, default=FG) -> list[Span]:
    """Split a line with ANSI color codes into (text, rgb) pieces."""
    out: list[Span] = []
    color, pos = default, 0
    for match in ESCAPE.finditer(line):
        if match.start() > pos:
            out.append((line[pos : match.start()], color))
        codes = [c for c in match.group(1).split(";") if c and c != "1"]
        color = ANSI.get(codes[-1], default) if codes else default
        pos = match.end()
    if pos < len(line):
        out.append((line[pos:], color))
    return out


def wrap(line: list[Span], fnt, width: int) -> list[list[Span]]:
    """Soft-wrap a colored line so long quotes stay inside the window."""
    rows: list[list[Span]] = [[]]
    used = 0.0
    for text, color in line:
        for word in re.split(r"(\s+)", text):
            if not word:
                continue
            size = fnt.getlength(word)
            if used + size > width and used > 0 and not word.isspace():
                rows.append([("      ", color)])
                used = fnt.getlength("      ")
            if word.isspace() and len(rows) > 1 and len(rows[-1]) == 1:
                continue  # no space right after a wrap
            rows[-1].append((word, color))
            used += size
    return rows


def execute(command: str) -> list[str]:
    env = dict(os.environ, FORCE_COLOR="1", COLUMNS="120")
    env.pop("NO_COLOR", None)
    result = subprocess.run(command, shell=True, cwd=EXAMPLE, env=env, capture_output=True, text=True)
    return (result.stdout + result.stderr).rstrip("\n").splitlines()


def frame(screen: list[list[Span]], fnt, cursor: bool) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(img)
    for i, dot in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse((MARGIN + i * 22, 12, MARGIN + i * 22 + 12, 24), fill=dot)
    visible = screen[-((HEIGHT - 52) // LINE) :]
    y, x = 44, MARGIN
    for line in visible:
        x = MARGIN
        for text, color in line:
            draw.text((x, y), text, font=fnt, fill=color)
            x += fnt.getlength(text)
        y += LINE
    if cursor and visible:
        draw.rectangle((x + 2, y - LINE + 3, x + 11, y - 3), fill=GRAY)
    return img


def main() -> None:
    fnt = font()
    frames: list[Image.Image] = []
    durations: list[int] = []
    screen: list[list[Span]] = []

    def snap(cursor: bool, ms: int) -> None:
        frames.append(frame(screen, fnt, cursor))
        durations.append(ms)

    for shown, pause in DEMO:
        is_comment = shown.startswith("#")
        if screen and is_comment:
            screen.clear()
        color = GRAY if is_comment else FG
        screen.append([("$ ", PROMPT)])
        snap(True, 300)
        for i in range(3, len(shown) + 3, 3):
            screen[-1] = [("$ ", PROMPT), (shown[:i], color)]
            snap(True, 30)
        snap(True, 250)
        if not is_comment:
            for line in execute(shown):
                screen.extend(wrap(spans(line), fnt, WIDTH - 2 * MARGIN))
            screen.append([])
            snap(False, pause)

    target = ROOT / "docs" / "demo.gif"
    target.parent.mkdir(exist_ok=True)
    palette = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in frames]
    palette[0].save(
        target, save_all=True, append_images=palette[1:], duration=durations, loop=0, optimize=True
    )
    print(f"{target} ({target.stat().st_size // 1024} KB, {len(frames)} frames)", file=sys.stderr)


if __name__ == "__main__":
    main()
