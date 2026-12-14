import datetime as dt
import unittest

from stuck_report.errors import ExportError
from stuck_report.ingest import parse_export


class ExportIngestionTests(unittest.TestCase):
    def test_headers_match_ignoring_case_outer_whitespace_and_bom(self):
        text = (
            " \ufeff candidate name \ufeff , EMAIL\t,\ufeffJob Title,"
            " Hiring Manager ,\ufeff Status , Status Date \ufeff, Assessment Score \n"
            "Alice Adams,alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,80\n"
        )

        parsed = parse_export(text)

        self.assertEqual(len(parsed.rows), 1)
        alice = parsed.rows[0]
        self.assertEqual(alice.candidate_name, "Alice Adams")
        self.assertEqual(alice.email, "alice@example.com")
        self.assertEqual(alice.job_title, "Plumber")
        self.assertEqual(alice.hiring_manager, "Pat Manager")
        self.assertEqual(alice.status, "Assessment Completed")
        self.assertEqual(alice.status_date_raw, "2026-11-29")
        self.assertEqual(alice.assessment_score, "80")

    def test_missing_and_duplicate_headers_are_all_named_without_fuzzy_matching(self):
        text = (
            "Candidate,Email,Job Title,Hiring Manager,status,status date, status date ,Assessment Score\n"
            "Alice Adams,alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,2026-11-29,80\n"
        )

        with self.assertRaises(ExportError) as caught:
            parse_export(text)

        message = str(caught.exception)
        self.assertIn("missing required header", message.lower())
        self.assertIn("Candidate Name", message)
        self.assertIn("duplicate required header", message.lower())
        self.assertIn("Status Date", message)

    def test_line_numbers_use_record_start_line_across_blank_and_multiline_rows(self):
        text = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score\n"
            "\n"
            "\"Alice\nAdams\",alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,80\n"
            "Bob Brown,bob@example.com,Electrician,Pat Manager,"
            "New candidate,2026-11-22,\n"
        )

        parsed = parse_export(text)

        self.assertEqual([row.line_number for row in parsed.rows], [3, 5])
        self.assertEqual(parsed.rows[0].candidate_name, "Alice\nAdams")

    def test_extra_columns_are_trimmed_and_exact_duplicates_named_once(self):
        text = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score,"
            " \ufeff Recruiter Notes ,Recruiter Notes,recruiter notes, Other ,\n"
            "Alice Adams,alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,80,first,second,third,fourth,\n"
        )

        parsed = parse_export(text)

        self.assertEqual(
            parsed.extra_columns, ["Recruiter Notes", "recruiter notes", "Other"]
        )

    def test_status_date_formats_and_invalid_dates(self):
        header = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score"
        )
        rows = [
            "Alice ISO,alice@example.com,Plumber,Pat Manager,Assessment Completed, 2026-11-29 ,80",
            "Bob English,bob@example.com,Plumber,Pat Manager,Assessment Completed, 29 Nov 2026 ,80",
            "Cara US,cara@example.com,Plumber,Pat Manager,Assessment Completed, 11/29/2026 ,80",
            "Dana Single, dana@example.com ,Plumber,Pat Manager,Assessment Completed,11/9/2026,80",
            "Eve Blank,eve@example.com,Plumber,Pat Manager,Assessment Completed,   ,80",
            "Frank Invalid,frank@example.com,Plumber,Pat Manager,Assessment Completed,2026-02-30,80",
            "Gina Unsupported,gina@example.com,Plumber,Pat Manager,Assessment Completed,November 29 2026,80",
            "Hank Ambiguous,hank@example.com,Plumber,Pat Manager,Assessment Completed,29/11/2026,80",
            "Ivan Future,ivan@example.com,Plumber,Pat Manager,Assessment Completed,2026-12-01,80",
        ]
        text = "\n".join([header, *rows]) + "\n"

        parsed = parse_export(text, as_of=dt.date(2026, 11, 30))

        self.assertEqual(len(parsed.rows), len(rows))
        expected_same_date = {
            "Alice ISO": dt.date(2026, 11, 29),
            "Bob English": dt.date(2026, 11, 29),
            "Cara US": dt.date(2026, 11, 29),
            "Dana Single": dt.date(2026, 11, 9),
        }
        by_name = {row.candidate_name: row for row in parsed.rows}
        for name, expected_date in expected_same_date.items():
            with self.subTest(name=name):
                row = by_name[name]
                self.assertEqual(row.status_date, expected_date)
                self.assertIsNone(row.status_date_error)
                self.assertIsNone(row.status_date_error_kind)

        blank = by_name["Eve Blank"]
        self.assertIsNone(blank.status_date)
        self.assertIsNone(blank.status_date_error)
        self.assertIsNone(blank.status_date_error_kind)
        self.assertEqual(blank.status_date_raw, "   ")

        expected_errors = {
            "Frank Invalid": ("invalid", "2026-02-30"),
            "Gina Unsupported": ("unsupported", "November 29 2026"),
            "Hank Ambiguous": ("ambiguous", "29/11/2026"),
            "Ivan Future": ("future", "2026-12-01"),
        }
        for name, (kind, raw_value) in expected_errors.items():
            with self.subTest(name=name):
                row = by_name[name]
                self.assertIsNone(row.status_date)
                self.assertEqual(row.status_date_error_kind, kind)
                self.assertIn(raw_value, row.status_date_error)
                self.assertEqual(row.status_date_raw, raw_value)
                self.assertGreaterEqual(row.line_number, 2)
                self.assertTrue(row.email)
                self.assertTrue(row.job_title)
                self.assertTrue(row.hiring_manager)

        ambiguous = by_name["Hank Ambiguous"]
        self.assertIn("day-first", ambiguous.status_date_error)
        self.assertNotEqual(ambiguous.status_date, dt.date(2026, 11, 29))


if __name__ == "__main__":
    unittest.main()
