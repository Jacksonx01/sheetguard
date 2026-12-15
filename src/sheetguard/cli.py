"""Command line interface for sheetguard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import infer_rules, load_rules, parse_csv, validate_rows


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8-sig")


def _cmd_check(args: argparse.Namespace) -> int:
    headers, rows = parse_csv(_read(args.data))
    if not headers:
        print("error: no header row found in CSV", file=sys.stderr)
        return 2
    rules = load_rules(_read(args.rules))
    report = validate_rows(headers, rows, rules)

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        for issue in report.issues:
            where = "header" if issue.row == 0 else f"row {issue.row}"
            print(f"{where} [{issue.column}] {issue.severity} "
                  f"({issue.rule}): {issue.message}")
        print(f"{report.rows} rows checked, "
              f"{len(report.errors)} errors, {len(report.warnings)} warnings")
        if report.ok and not report.warnings:
            print("OK")

    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    headers, _rows = parse_csv(_read(args.data))
    if not headers:
        print("error: no header row found in CSV", file=sys.stderr)
        return 2
    print(json.dumps(infer_rules(headers), ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="sheetguard",
        description="Validate CSV data against a small JSON rules file "
                    "before import or rendering.")
    parser.add_argument("--version", action="version",
                        version=f"sheetguard {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="validate a CSV file against rules")
    check.add_argument("data", help="CSV file, or - for stdin")
    check.add_argument("--rules", required=True, help="rules JSON file")
    check.add_argument("--json", action="store_true", help="JSON report")
    check.add_argument("--strict", action="store_true",
                       help="exit 1 on warnings too")
    check.set_defaults(func=_cmd_check)

    init = sub.add_parser(
        "init", help="print a starter rules JSON inferred from CSV headers")
    init.add_argument("data", help="CSV file, or - for stdin")
    init.set_defaults(func=_cmd_init)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
