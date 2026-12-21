# tablebrief

**Give a chatbot a short, exact profile of your spreadsheet instead of the whole file, then check the numbers it answers against the data.** Works with CSV and Excel, offline, with one dependency.

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-openpyxl-brightgreen)
![license](https://img.shields.io/badge/license-MIT-green)

![tablebrief turning a CSV into a short brief and checking a chatbot's numbers](docs/demo.gif)

```bash
pipx install git+https://github.com/victorbarrera1/tablebrief
```

## Why

Pasting a spreadsheet into ChatGPT, Claude or Gemini goes wrong in two ways. Big files don't fit, or get cut without warning, so the assistant answers from the first few hundred rows. And even when the whole file fits, language models add up columns badly: a total that is off by a few thousand reads exactly as confident as a right one. Teams then put those numbers in a report.

tablebrief fixes both ends:

- **`brief`** computes the facts a chatbot needs from *every* row (types, totals, averages, ranges, the top values, totals by group) and adds a few sample rows. A 260 KB sales export becomes about 5 KB you can paste anywhere, with figures that are already right.
- **`check`** reads the answer you got back, finds every number in it, works out which calculation the sentence describes ("North sales", "average discount", "share of revenue") and runs it on the file. You see which numbers match, which are close, and which are wrong and what they should be.

## Usage

```bash
tablebrief brief orders.csv | pbcopy          # paste into your chatbot, then ask your question
tablebrief check orders.csv answer.md         # paste its answer into answer.md (or pipe it with -)
```

```
✓ $37,932.85  = sum of Revenue where Category = Monitors
    “Monitors were the biggest category with $37,932.85, about 51% of revenue.”
✓ 51%  = share of Revenue total where Category = Monitors
✗ $27,913.80  sum of Revenue where Region = Online is 24,913.80
    “The Online region brought in $27,913.80.”
✓ 5%  = mean of Discount (as %)

9 numbers: 7 match the data, 0 close, 2 wrong, 0 not found
```

The check also works on an answer from a chatbot that had the whole file, from a colleague's report or from your own draft.

### What the brief contains

- Every column with its type (number, date, category, identifier, text) and the right summary: sum, mean, median, min and max for numbers; range for dates; the most common values with counts for categories.
- Totals of the main amount columns (sales, revenue, cost, quantity...) by each small category column.
- A few sample rows: the first two and three random ones, so the assistant sees the real shape of the data.
- A closing line asking the assistant to say which calculation it would run instead of guessing about rows it can't see.

### What the check understands

| In the answer | Computation |
|---|---|
| "total", "revenue", "in all", "en total" | sum |
| "average", "per order", "promedio" | mean |
| "median", "highest", "lowest", "biggest" | median, max, min |
| "orders", "rows", "how many", "cantidad" | count |
| "36% of sales", "share" | share of the column total |
| a value of a category column ("North", "Monitors", "Home Office") | filter rows to that group |
| "smokers", "members" for a yes/no column | filter to *yes* (or *no* for "non-") |
| `$1.2M`, `3k`, `1.234,50`, `-$1,891.15`, `15%` for a 0.15 rate | units, decimal commas, negatives, rates |

Rounding is respected: "$732" matches 731.58 and "about 14,000" matches 13,990. Years, dates and times are skipped. A small number with no named calculation ("3 ideas") is never marked right by coincidence.

## Options

| Option | What it does |
|---|---|
| `--sheet NAME` | Sheet of an Excel file (default: the first). `tablebrief sheets book.xlsx` lists them. |
| `--header yes\|no` | Say if the first row is a header when the guess is wrong |
| `brief --rows 5` | Sample rows to include (0 for none) |
| `brief --no-groups` | Leave out totals by group |
| `check --format json` | Results for scripts |
| `check --fail-on wrong` | Verdicts that make the exit code 1 (add `close` or `unverified` to be stricter) |

## Limits

- `check` verifies single-step calculations with up to one filter per column: sums, means, counts, min, max, median and shares. It does not follow multi-step reasoning like growth rates between two dates or ratios of two columns; those come out as "not found", never as right.
- It finds a column from the words of the sentence. When the answer calls `Revenue` "income", tablebrief tries every number column, so the number is still found if it is right.
- Large files are read into memory: fine for hundreds of thousands of rows, not for many millions.
- Formulas in Excel files are read as their last saved values.

## Tested with

- The made-up shop in `examples/sales` (600 orders), which runs in CI.
- Real public data: the seaborn [tips](https://github.com/mwaskom/seaborn-data) dataset and a 1,000-line sample of the Tableau Superstore orders. With AI-style answers that mixed right and wrong figures, every right total, group sum, share, mean and maximum was confirmed (one 75% share came out as close to the real 75.8%), the four wrong figures (two group totals, an average and the total for one sex) were flagged with the real value, and an invented one (a party of 8 people) came out as not found. The data is not included in this repo.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). A sentence that tablebrief misread, with the column names of the file, is the most useful bug report.

## License

[MIT](LICENSE)
