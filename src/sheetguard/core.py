"""Core validation logic for sheetguard.

Validate CSV rows against a small JSON rules document. Zero dependencies,
standard library only, fully offline.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime

__all__ = [
    "Issue",
    "Report",
    "infer_rules",
    "load_rules",
    "parse_csv",
    "validate_rows",
]

_VALID_TYPES = {"string", "number", "integer", "date"}
_MAX_VALUE_LEN = 40


@dataclass
class Issue:
    row: int  # 1-based data row; 0 means header / file-level
    column: str
    rule: str
    severity: str  # "error" | "warning"
    message: str
    value: str = ""

    def to_dict(self) -> dict:
        return {
            "row": self.row,
            "column": self.column,
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
            "value": self.value,
        }


@dataclass
class Report:
    rows: int
    columns: list
    issues: list = field(default_factory=list)

    @property
    def errors(self) -> list:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "rows": self.rows,
            "columns": self.columns,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


def _truncate(value: str) -> str:
    value = "" if value is None else str(value)
    if len(value) > _MAX_VALUE_LEN:
        return value[: _MAX_VALUE_LEN - 1] + "…"
    return value


def parse_csv(text: str):
    """Return (headers, rows) where rows are dicts keyed by header."""
    # utf-8-sig handling is done by caller for files; strip BOM here too.
    if text.startswith("\ufeff"):
        text = text[1:]
    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip() for h in (reader.fieldnames or []) if h is not None]
    rows = []
    for raw in reader:
        row = {}
        for key, value in raw.items():
            if key is None:
                continue
            row[key.strip()] = "" if value is None else value
        # Skip fully blank lines.
        if all((v or "").strip() == "" for v in row.values()):
            continue
        rows.append(row)
    return headers, rows


def load_rules(text: str) -> dict:
    """Parse and sanity-check a rules JSON document."""
    try:
        rules = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"rules file is not valid JSON: {exc}") from exc
    if not isinstance(rules, dict):
        raise ValueError("rules file must be a JSON object")
    columns = rules.get("columns", {})
    if not isinstance(columns, dict):
        raise ValueError('"columns" must be an object mapping column -> rules')
    for name, spec in columns.items():
        if not isinstance(spec, dict):
            raise ValueError(f'column "{name}": rules must be an object')
        ctype = spec.get("type", "string")
        if ctype not in _VALID_TYPES:
            raise ValueError(
                f'column "{name}": unknown type "{ctype}" '
                f"(expected one of {sorted(_VALID_TYPES)})"
            )
        if "pattern" in spec:
            try:
                re.compile(spec["pattern"])
            except re.error as exc:
                raise ValueError(f'column "{name}": invalid pattern: {exc}') from exc
        if "enum" in spec and not isinstance(spec["enum"], list):
            raise ValueError(f'column "{name}": "enum" must be a list')
    required = rules.get("required_columns", [])
    if not isinstance(required, list):
        raise ValueError('"required_columns" must be a list')
    return rules


def infer_rules(headers: list) -> dict:
    """Starter rules inferred from headers: every column, nothing required."""
    return {
        "required_columns": list(headers),
        "columns": {
            h: {"required": False, "type": "string"} for h in headers
        },
    }


def _is_number(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False


def _is_integer(value: str) -> bool:
    try:
        int(value, 10)
        return True
    except ValueError:
        # Accept "3.0"? No — that is a data smell worth flagging.
        return False


def _is_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        pass
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_rows(headers: list, rows: list, rules: dict) -> Report:
    """Validate parsed CSV rows against rules. Row numbers are 1-based
    data rows (the header is not counted)."""
    report = Report(rows=len(rows), columns=list(headers))
    col_rules = rules.get("columns", {}) or {}
    required_columns = rules.get("required_columns", []) or []

    for col in required_columns:
        if col not in headers:
            report.issues.append(Issue(
                row=0, column=col, rule="required_columns",
                severity="error",
                message=f'required column "{col}" is missing from the CSV header',
            ))

    for col, spec in col_rules.items():
        if spec.get("required") and col not in headers:
            report.issues.append(Issue(
                row=0, column=col, rule="required",
                severity="error",
                message=f'required column "{col}" is missing from the CSV header',
            ))

    for col in headers:
        if col not in col_rules and col not in required_columns:
            report.issues.append(Issue(
                row=0, column=col, rule="unknown_column",
                severity="warning",
                message=f'column "{col}" has no rules (unknown column)',
            ))

    seen_unique = {col: {} for col, spec in col_rules.items() if spec.get("unique")}

    for idx, row in enumerate(rows, start=1):
        for col, spec in col_rules.items():
            if col not in headers:
                continue
            raw = row.get(col, "")
            value = "" if raw is None else str(raw).strip()

            if value == "":
                if spec.get("required"):
                    report.issues.append(Issue(
                        row=idx, column=col, rule="required",
                        severity="error",
                        message="required value is empty",
                        value="",
                    ))
                continue

            ctype = spec.get("type", "string")
            numeric = None
            if ctype == "number":
                if not _is_number(value):
                    report.issues.append(Issue(
                        row=idx, column=col, rule="type", severity="error",
                        message=f'expected a number, got "{_truncate(value)}"',
                        value=_truncate(value),
                    ))
                else:
                    numeric = float(value)
            elif ctype == "integer":
                if not _is_integer(value):
                    report.issues.append(Issue(
                        row=idx, column=col, rule="type", severity="error",
                        message=f'expected an integer, got "{_truncate(value)}"',
                        value=_truncate(value),
                    ))
                else:
                    numeric = int(value, 10)
            elif ctype == "date":
                if not _is_date(value):
                    report.issues.append(Issue(
                        row=idx, column=col, rule="type", severity="error",
                        message=f'expected an ISO date (YYYY-MM-DD), got "{_truncate(value)}"',
                        value=_truncate(value),
                    ))

            if numeric is not None:
                if "min" in spec and numeric < spec["min"]:
                    report.issues.append(Issue(
                        row=idx, column=col, rule="min", severity="error",
                        message=f'value {value} is below min {spec["min"]}',
                        value=_truncate(value),
                    ))
                if "max" in spec and numeric > spec["max"]:
                    report.issues.append(Issue(
                        row=idx, column=col, rule="max", severity="error",
                        message=f'value {value} is above max {spec["max"]}',
                        value=_truncate(value),
                    ))

            if "max_length" in spec and len(value) > spec["max_length"]:
                report.issues.append(Issue(
                    row=idx, column=col, rule="max_length", severity="error",
                    message=f'length {len(value)} exceeds max_length {spec["max_length"]}',
                    value=_truncate(value),
                ))
            if "min_length" in spec and len(value) < spec["min_length"]:
                report.issues.append(Issue(
                    row=idx, column=col, rule="min_length", severity="error",
                    message=f'length {len(value)} is below min_length {spec["min_length"]}',
                    value=_truncate(value),
                ))

            if "enum" in spec and value not in [str(v) for v in spec["enum"]]:
                report.issues.append(Issue(
                    row=idx, column=col, rule="enum", severity="error",
                    message=f'value "{_truncate(value)}" is not one of {spec["enum"]}',
                    value=_truncate(value),
                ))

            if "pattern" in spec and not re.search(spec["pattern"], value):
                report.issues.append(Issue(
                    row=idx, column=col, rule="pattern", severity="error",
                    message=f'value "{_truncate(value)}" does not match pattern {spec["pattern"]}',
                    value=_truncate(value),
                ))

            if col in seen_unique:
                if value in seen_unique[col]:
                    report.issues.append(Issue(
                        row=idx, column=col, rule="unique", severity="error",
                        message=(
                            f'duplicate value "{_truncate(value)}" '
                            f'(first seen on row {seen_unique[col][value]})'
                        ),
                        value=_truncate(value),
                    ))
                else:
                    seen_unique[col][value] = idx

    return report
