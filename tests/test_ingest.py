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


if __name__ == "__main__":
    unittest.main()
