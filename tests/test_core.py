import json
import unittest

from sheetguard import infer_rules, load_rules, parse_csv, validate_rows
from sheetguard.cli import main


def check(csv_text, rules):
    headers, rows = parse_csv(csv_text)
    return validate_rows(headers, rows, rules)


class RuleTests(unittest.TestCase):
    def test_clean_data_passes(self):
        report = check(
            "name,price\nA,7.98\nB,8.02\n",
            {"columns": {"name": {"required": True, "unique": True},
                         "price": {"type": "number", "min": 0, "max": 20}}},
        )
        self.assertTrue(report.ok)
        self.assertEqual(report.issues, [])

    def test_required_empty_value(self):
        report = check("name,price\n,7.98\n",
                       {"columns": {"name": {"required": True}}})
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0].rule, "required")
        self.assertEqual(report.errors[0].row, 1)

    def test_number_type_and_range(self):
        report = check(
            "price\nabc\n-1\n99\n",
            {"columns": {"price": {"type": "number", "min": 0, "max": 20}}},
        )
        rules_hit = [i.rule for i in report.errors]
        self.assertEqual(rules_hit, ["type", "min", "max"])

    def test_integer_type(self):
        report = check("count\n3\n3.5\nx\n",
                       {"columns": {"count": {"type": "integer"}}})
        self.assertEqual([i.row for i in report.errors], [2, 3])

    def test_date_type(self):
        report = check("opened\n2024-03-01\n2024-13-40\nsoon\n",
                       {"columns": {"opened": {"type": "date"}}})
        self.assertEqual([i.row for i in report.errors], [2, 3])

    def test_enum(self):
        report = check("status\non\nopen\n",
                       {"columns": {"status": {"enum": ["on", "off"]}}})
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0].rule, "enum")

    def test_pattern(self):
        report = check("code\nQD-001\nbad\n",
                       {"columns": {"code": {"pattern": r"^[A-Z]{2}-\d+$"}}})
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0].rule, "pattern")

    def test_max_length(self):
        report = check("name\n" + "x" * 21 + "\n",
                       {"columns": {"name": {"max_length": 20}}})
        self.assertEqual(report.errors[0].rule, "max_length")

    def test_unique_duplicates_report_first_row(self):
        report = check("name\nA\nB\nA\n",
                       {"columns": {"name": {"unique": True}}})
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0].row, 3)
        self.assertIn("row 1", report.errors[0].message)

    def test_row_numbering_is_one_based_data_rows(self):
        report = check("name,price\nA,1\nB,bad\n",
                       {"columns": {"price": {"type": "number"}}})
        self.assertEqual(report.errors[0].row, 2)

    def test_unknown_column_is_warning(self):
        report = check("name,extra\nA,1\n",
                       {"columns": {"name": {"required": True}}})
        self.assertTrue(report.ok)
        self.assertEqual(len(report.warnings), 1)
        self.assertEqual(report.warnings[0].rule, "unknown_column")

    def test_required_columns_missing(self):
        report = check("name\nA\n",
                       {"required_columns": ["name", "price"], "columns": {}})
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0].column, "price")
        self.assertEqual(report.errors[0].row, 0)

    def test_optional_empty_skips_other_rules(self):
        report = check("price\n\n",
                       {"columns": {"price": {"type": "number"}}})
        # Blank line is skipped entirely; no rows, no errors.
        self.assertEqual(report.rows, 0)
        self.assertTrue(report.ok)

    def test_long_value_truncated_in_report(self):
        report = check("code\n" + "z" * 100 + "\n",
                       {"columns": {"code": {"pattern": "^A$"}}})
        self.assertLessEqual(len(report.errors[0].value), 40)


class RulesAndInitTests(unittest.TestCase):
    def test_load_rules_rejects_bad_json(self):
        with self.assertRaises(ValueError):
            load_rules("{not json")

    def test_load_rules_rejects_unknown_type(self):
        with self.assertRaises(ValueError):
            load_rules(json.dumps({"columns": {"x": {"type": "blob"}}}))

    def test_infer_rules_from_headers(self):
        rules = infer_rules(["name", "price"])
        self.assertEqual(rules["required_columns"], ["name", "price"])
        self.assertFalse(rules["columns"]["name"]["required"])
        self.assertEqual(rules["columns"]["price"]["type"], "string")

    def test_cli_init_and_check_exit_codes(self):
        import io
        import os
        import tempfile
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as tmp:
            data = os.path.join(tmp, "data.csv")
            rules_path = os.path.join(tmp, "rules.json")
            with open(data, "w", encoding="utf-8") as fh:
                fh.write("name,price\nA,7.98\nA,bad\n")
            with open(rules_path, "w", encoding="utf-8") as fh:
                json.dump({"columns": {
                    "name": {"required": True, "unique": True},
                    "price": {"type": "number"},
                }}, fh)

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["init", data]), 0)
            inferred = json.loads(buf.getvalue())
            self.assertEqual(inferred["required_columns"], ["name", "price"])

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["check", data, "--rules", rules_path]), 1)
            self.assertIn("row 2", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
