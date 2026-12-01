# Changelog

All notable changes to CSV Quality Gate. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- A header that names the same column twice is reported as `duplicate_column` instead of silently
  collapsing to the last of them. Every rule written for that name was checked against one column
  and the others were never read, so a bad value in a skipped copy did not appear in the report,
  did not fail the gate, and was copied into `passed.csv` as clean data.
- A number in a cell has to be plain digits. `int()` and `float()` accept Python literal syntax and
  every Unicode digit, so `1_000` parsed as 1000, the full-width `１２３` as 123 and the Arabic-Indic
  `٤٢` as 42. All three passed the type rule, satisfied `min` and `max`, and reached `passed.csv`,
  where anything downstream that is not Python then fails on them.
- `report.json` and `report.md` are written as UTF-8, like `report.html` already was. They took the
  platform default, so on a Windows runner a single accented value ended the run with
  `UnicodeEncodeError` after every check had passed, and the baseline reader opens `report.json` as
  UTF-8 so the write and the read did not agree.
- `infer` reads `NULL`, `N/A`, `NA`, `NONE` and `NIL` as missing. It used to read them as ordinary
  strings, so a column that was entirely `NULL` came out `"required": true` and a few of them came
  out in an `allowed` list. A file passed the rules drafted from it while holding no data at all.
  The placeholders found are written into `dataset.null_values`.
- `--baseline` refuses a baseline that was checked with different rules, instead of producing a
  confident diff between two unrelated datasets that `--fail-on-worse` then failed the build on.
  The file name is deliberately not checked, since a daily pipeline writes a new one each day.
- An older baseline with no `row_pass_rate` no longer prints `row pass rate None% to 98.5%`.
- `--fail-on-worse` no longer fails a passing run because a rule that only warns appeared.
  `by_rule` counts errors and warnings together, so the two flags were tangled and there was no way
  to ask for one without the other. The summary now carries `error_rules` as well.
- A column or rule name containing `|` no longer breaks the Markdown tables. The HTML report already
  escaped every value; the Markdown one now does too.
- `"max": "today"` is one date for the whole run. The clock was read once per cell, so a run that
  crossed midnight judged its first rows against one date and its last rows against the next.

### Changed
- A column's fixed rules are worked out once per run rather than for every cell, and `allowed` is
  held as a set. 200,000 rows across four columns, one of them a date with both bounds: 2.30s
  before, 1.19s after.

### Added
- `--baseline`, pointing at an earlier `--out` folder, reports what changed since that run: errors,
  warnings, row pass rate, rules that stopped breaking, and rules broken for the first time.
  `--fail-on-worse` turns that into a failure, which catches data rotting under a `--max-error-rate`
  tolerance where the status stays PASS. A missing baseline is reported and does not fail the run.
- `null_values`, the placeholder strings that mean "no value" in a column, such as `NULL`, `N/A`, or `-`.
  Set it per column or once for the whole file under `dataset`. A placeholder is then treated exactly like
  a blank cell, so `required` catches it, no other rule reports it, and it counts towards `max_blank_rate`.

## [1.3.1] - 2026-10-31

### Changed
- The GitHub Action's display name is now "Data Quality Gate for CSV", because the Marketplace
  needs a unique name. Workflows that use the Action do not change.

## [1.3.0] - 2026-10-31

### Added
- Check several files with the same rules in one run, each with its own report folder; `--junit` writes
  one test suite per file.
- `--delimiter` for semicolon, tab, and pipe separated files, in checks, inference, quarantine, and the
  GitHub Action.
- `min` and `max` for date columns, and `"max": "today"` to catch dates in the future.
- `max_blank_rate`, a limit on how much of a column may be blank.

### Fixed
- Files saved by Excel as "CSV UTF-8" start with an invisible byte-order mark, which made the first
  column look missing. They are now read correctly.
- A rules file with a text bound such as `"min": "5"` on a number column crashed the check. It is now
  rejected with a clear message when the rules load.

## [1.2.0] - 2026-10-31

### Added
- `pip install .` gives a `qualitygate` command.
- `--max-error-rate PERCENT` passes a run when at most that share of rows have errors. File-wide errors
  still fail.
- `compare` dataset rules check two columns in the same row, like `ship_date >= order_date`, using each
  column's type.
- `report.html`, a self-contained report with summary cards and example issues, in light or dark mode.
- A reusable GitHub Action (`action.yml`) that fails on bad data, writes the report into the job summary,
  and sets `status`, `errors`, and `row-pass-rate` outputs. CI tests the action itself.
- ruff linting in CI, including security rules.
- Licensed under the Apache License 2.0 (`LICENSE` and `NOTICE`).

## [1.1.0] - 2026-10-30

### Added
- `qualitygate infer FILE.csv` drafts a rules file from a known-good CSV: types, required, unique,
  never-negative numbers, and short lists of allowed values.
- `--quarantine FOLDER` writes `passed.csv` and `failed.csv`, so a pipeline can load the good rows and
  hold back the rest with their line numbers and error reasons.
- `--junit FILE` writes a JUnit XML test report that GitHub Actions, Jenkins, and Azure DevOps display.
- `--version`.
- Property-based tests with Hypothesis: any file passes the rules inferred from it, and summary counts
  always add up.

### Fixed
- `infer --out` into a folder that did not exist raised an unhandled error.

### Security
- CI runs with a read-only token, without stored checkout credentials, and with every action pinned to a
  commit SHA.

## [1.0.0] - 2026-10-11

### Added
- Rules-driven checks for CSV files (type, required, range, allowed values, pattern, length, unique,
  severity), dataset checks, JSON and Markdown reports, and exit codes for CI.
