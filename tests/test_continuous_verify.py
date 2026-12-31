import unittest

from scripts.continuous_verify import parse_checks


class ParseChecksTests(unittest.TestCase):
    def test_ignores_markdown_header_and_separator(self):
        report = """# Verification report

| Check | Result |
|---|---|
| Adapter | PASS |
| Bubblewrap | NOT RUN: unavailable |
| QEMU | FAIL |
"""
        self.assertEqual(
            parse_checks(report),
            [
                {"name": "Adapter", "status": "PASS", "detail": "PASS"},
                {"name": "Bubblewrap", "status": "NOT RUN",
                 "detail": "NOT RUN: unavailable"},
                {"name": "QEMU", "status": "FAIL", "detail": "FAIL"},
            ],
        )

    def test_separator_variants_are_not_checks(self):
        report = "| Check | Result |\n|:---|---:|\n| One | PASS |\n"
        self.assertEqual(len(parse_checks(report)), 1)
        self.assertEqual(parse_checks(report)[0]["name"], "One")

    def test_empty_and_non_table_lines_are_ignored(self):
        self.assertEqual(parse_checks("not a row\n| | |\n| Real | PASS |"), [
            {"name": "Real", "status": "PASS", "detail": "PASS"}
        ])


if __name__ == "__main__":
    unittest.main()
