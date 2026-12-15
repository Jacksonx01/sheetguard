# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-15

### Added

- `sheetguard check data.csv --rules rules.json`: validate CSV rows against
  per-column JSON rules — `required`, `type` (`string`/`number`/`integer`/
  ISO `date`), `min`/`max`, `min_length`/`max_length`, `enum`, `pattern`,
  and `unique` — plus top-level `required_columns` and unknown-column
  warnings. Reports carry 1-based data row numbers; exit code 1 on errors,
  `--strict` also fails on warnings, `--json` for tooling.
- `sheetguard init data.csv`: print a starter rules JSON inferred from the
  CSV headers.
- Library API: `parse_csv`, `load_rules`, `validate_rows`, `infer_rules`.
- Bilingual (English/Chinese) READMEs, gas-station examples with a passing
  and a deliberately failing CSV, and a zero-dependency test suite.
