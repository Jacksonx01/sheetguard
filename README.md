# sheetguard

**Validate CSV data against a small JSON rules file before you import it,
render it, or ship it — required fields, types, ranges, enums, patterns, and
duplicates, with row numbers you can act on.**

**导入、渲染或发布之前，用一份小小的 JSON 规则校验 CSV 数据——必填、类型、
范围、枚举、正则、重复值，报错带行号，拿到就能改。**

[中文说明](README.zh-CN.md) · [English](#quick-start)

A spreadsheet handed over by a client, exported from another system, or
edited by hand will eventually contain a price that says `not-a-price`, a
duplicated name, or a status nobody agreed on. sheetguard is the small gate
you run before that data reaches a database import, a batch render, or a
customer-facing page: one JSON file describes what each column must look
like, and the checker reports every violation with its 1-based data row,
column, rule, and offending value.

- Zero dependencies. Python 3.9+, standard library only. Fully offline.
- Rules are plain JSON — reviewable in a pull request, no code to write.
- Exit code `1` on errors, so it drops into CI or a pre-import script.
- `--json` report for tooling; `--strict` also fails on warnings
  (for example, columns that have no rules).

## Quick start

```bash
pip install sheetguard        # once published to PyPI
# or from source:
git clone https://github.com/Jacksonx01/sheetguard.git
cd sheetguard && pip install -e .
```

```bash
sheetguard check examples/stations.csv --rules examples/rules.json
# 4 rows checked, 0 errors, 0 warnings
# OK

sheetguard check examples/stations-bad.csv --rules examples/rules.json
# row 2 [name] error (unique): duplicate value "Anxin Central" (first seen on row 1)
# row 2 [price_92] error (type): expected a number, got "not-a-price"
# 3 rows checked, 2 errors, 0 warnings   (exit code 1)
```

No rules file yet? Generate a starter from the CSV headers and tighten it:

```bash
sheetguard init data.csv > rules.json
```

## Rules format

```json
{
  "required_columns": ["name", "city", "price_92", "status"],
  "columns": {
    "name":     {"required": true, "max_length": 40, "unique": true},
    "city":     {"required": true, "max_length": 30},
    "price_92": {"required": true, "type": "number", "min": 0, "max": 20},
    "status":   {"required": true, "enum": ["on", "off"]},
    "code":     {"pattern": "^[A-Z]{2}-[0-9]+$"},
    "opened":   {"type": "date"}
  }
}
```

| Rule | Meaning |
|---|---|
| `required` | value must be non-empty (and the column must exist) |
| `type` | `string` (default), `number`, `integer`, or `date` (ISO `YYYY-MM-DD`) |
| `min` / `max` | numeric bounds for `number`/`integer` columns |
| `min_length` / `max_length` | text length bounds |
| `enum` | value must be one of the listed options |
| `pattern` | value must match the regular expression |
| `unique` | no duplicate values in this column |
| `required_columns` (top level) | these columns must exist in the header |

Columns present in the CSV but absent from the rules produce an
`unknown_column` warning — with `--strict`, that fails the check, which is
how you catch a renamed or newly added column before it surprises you.

## Library use

```python
from sheetguard import load_rules, parse_csv, validate_rows

headers, rows = parse_csv(open("data.csv", encoding="utf-8-sig").read())
rules = load_rules(open("rules.json", encoding="utf-8").read())
report = validate_rows(headers, rows, rules)
for issue in report.errors:
    print(issue.row, issue.column, issue.rule, issue.message)
```

## Limits, plainly

sheetguard checks shape, not truth: a price of `7.98` passes even if the
real price changed yesterday. It reads CSV only (export `.xlsx` to CSV
first), dates must be ISO format, and rules are per-column — cross-column
checks ("end date after start date") are not supported yet.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). A small CSV + rules pair that
reproduces a wrong verdict is the most useful bug report.

## License

MIT — see [LICENSE](LICENSE).
