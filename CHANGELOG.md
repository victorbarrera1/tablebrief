# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-21

### Added

- `tablebrief brief`: a compact profile of a CSV or Excel file with column types, summaries, totals by group and sample rows, computed from every row.
- `tablebrief check`: every number in an AI answer matched to the calculation its sentence describes (sum, mean, median, min, max, count, share, with group filters) and run on the file, with the real value when it differs.
- CSV with commas, semicolons or tabs, decimal commas, currency signs, units and percentages; Excel sheets with `--sheet`; files without a header row.
- `tablebrief sheets` to list the sheets of an Excel file, JSON output and exit codes for scripts.
