"""sheetguard: validate CSV data against a small JSON rules file."""

from .core import Issue, Report, infer_rules, load_rules, parse_csv, validate_rows

__version__ = "0.1.0"

__all__ = [
    "Issue",
    "Report",
    "__version__",
    "infer_rules",
    "load_rules",
    "parse_csv",
    "validate_rows",
]
