# Contributing to tablebrief

Thanks for helping! tablebrief is small on purpose: Python 3.10+, one runtime dependency (openpyxl), no network, and every number it prints can be recomputed by hand.

## Setup

```bash
git clone https://github.com/victorbarrera1/tablebrief && cd tablebrief
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Branches (git flow)

- `main` holds released versions only, each one tagged (`v0.1.0`, ...).
- `develop` is where the next version comes together.
- Work on `feature/<short-name>` branches created from `develop`, and open your PR against `develop`.
- Releases go through `release/<version>` and are merged into `main` and back into `develop`.
- Urgent fixes for a release go through `hotfix/<version>` from `main`.

## Commits

Small commits, one topic each, in the form `type(scope): description`, for example `fix(check): read "1,2 millones" as 1.2 million`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.

## What makes a good PR

- A test for every behavior change, with the smallest table and answer that show it.
- No new runtime dependencies, and nothing that needs a network connection or an API key.
- Never mark a number right by coincidence: prefer "not found" over a lucky match.
- New number formats or phrasings come with a sample in `tests/test_check.py`.
- Update `CHANGELOG.md` under **Unreleased**.

## Reporting a wrong verdict

Please include the sentence, the output of `tablebrief check FILE ANSWER --format json`, the column names and types from `tablebrief brief FILE --rows 0`, and what you expected. Share a few rows only if you can.
