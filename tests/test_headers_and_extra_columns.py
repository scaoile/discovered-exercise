import datetime as dt
import tempfile
import unittest
from pathlib import Path

from stuck_report.ingest import parse_export
from tests.cli_runner import REPO_ROOT, run_cli


MESSY_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "messy_export.csv"


class HeaderAndExtraColumnTests(unittest.TestCase):
    def test_reordered_headers_and_extra_column_are_accepted_and_named(self):
        parsed = parse_export(
            MESSY_FIXTURE.read_bytes().decode("utf-8"),
            as_of=dt.date(2026, 11, 30),
        )

        self.assertEqual(parsed.extra_columns, ["Preferred Contact"])
        self.assertEqual(
            [row.line_number for row in parsed.rows],
            list(range(2, 26)) + list(range(27, 38)),
        )
        date_cases = {row.candidate_name: row for row in parsed.rows}
        self.assertEqual(date_cases["Dana Date"].status_date, dt.date(2026, 11, 29))
        self.assertEqual(date_cases["Evan Example"].status_date, dt.date(2026, 11, 29))
        for name, expected_fragment in [
            ("Frank Future", "future"),
            ("Gina Guess", "day-first"),
            ("Hank Holiday", "invalid calendar date"),
            ("Iris Invalid", "unsupported Status Date format"),
        ]:
            with self.subTest(name=name):
                self.assertIsNone(date_cases[name].status_date)
                self.assertIn(expected_fragment, date_cases[name].status_date_error)
        alice = parsed.rows[0]
        self.assertEqual(alice.candidate_name, "Alice Adams")
        self.assertEqual(alice.email, "alice@example.com")
        self.assertEqual(alice.job_title, "Plumber")
        self.assertEqual(alice.hiring_manager, "Pat Manager")
        self.assertEqual(alice.status, "Assessment Completed")
        self.assertEqual(alice.status_date_raw, "2026-11-29")
        self.assertEqual(alice.assessment_score, "80")

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            result = run_cli(
                [
                    str(MESSY_FIXTURE),
                    "--config",
                    str(REPO_ROOT / "config.json"),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ]
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            date_dir = out_dir / "2026-11-30"
            index_path = date_dir / "index.html"
            pat_path = date_dir / "pat-manager.html"
            self.assertTrue(index_path.is_file())
            self.assertTrue(pat_path.is_file())
            self.assertFalse((date_dir / "quinn-manager.html").exists())

            index_html = index_path.read_text(encoding="utf-8")
            pat_html = pat_path.read_text(encoding="utf-8")

            self.assertEqual(index_html.count("Preferred Contact"), 1)
            self.assertNotIn("Preferred Contact", pat_html)
            for extra_value in [
                "EXTRA-CONTACT-ALPHA",
                "EXTRA-CONTACT-BETA",
                "EXTRA-CONTACT-GAMMA",
            ]:
                self.assertNotIn(extra_value, index_html)
                self.assertNotIn(extra_value, pat_html)

            self.assertIn("Alice Adams", pat_html)
            self.assertIn("Bob Brown", pat_html)
            self.assertNotIn("Carol Clark", pat_html)
            self.assertNotIn("New Score", pat_html)

            self.assertIn("No stuck candidates this week", index_html)
            self.assertIn("Quinn Manager", index_html)
            self.assertIn("Data Notes", index_html)
            self.assertIn("Missing Score", index_html)
            self.assertIn("New Score", index_html)
            self.assertIn("Send Score", index_html)
            self.assertIn("Status/score mismatch", index_html)
            self.assertNotIn("Status/score mismatch", pat_html)

    def test_missing_or_duplicate_header_fails_without_output(self):
        cases = [
            (
                "missing required header",
                "Candidate Name,Email,Job Title,Hiring Manager,Status,Assessment Score\n"
                "Alice Adams,alice@example.com,Plumber,Pat Manager,Assessment Completed,80\n",
                ["Status Date"],
            ),
            (
                "duplicate required header",
                "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score, status \n"
                "Alice Adams,alice@example.com,Plumber,Pat Manager,Assessment Completed,2026-11-29,80,Assessment Completed\n",
                ["Status"],
            ),
        ]

        for label, export_text, expected_headers in cases:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    export_path = tmp_path / "export.csv"
                    export_path.write_text(export_text, encoding="utf-8")
                    out_dir = tmp_path / "out"
                    date_dir = out_dir / "2026-11-30"
                    date_dir.mkdir(parents=True)
                    existing_index = date_dir / "index.html"
                    existing_index.write_text("existing index", encoding="utf-8")
                    existing_manager = date_dir / "pat-manager.html"
                    existing_manager.write_text("existing manager page", encoding="utf-8")
                    foreign_file = date_dir / "notes.txt"
                    foreign_file.write_text("keep me", encoding="utf-8")

                    result = run_cli(
                        [
                            str(export_path),
                            "--config",
                            str(REPO_ROOT / "config.json"),
                            "--out",
                            str(out_dir),
                            "--as-of",
                            "2026-11-30",
                        ]
                    )

                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertTrue(result.stderr.strip())
                    for header in expected_headers:
                        self.assertIn(header, result.stderr)
                    self.assertEqual(existing_index.read_text(encoding="utf-8"), "existing index")
                    self.assertEqual(
                        existing_manager.read_text(encoding="utf-8"),
                        "existing manager page",
                    )
                    self.assertEqual(foreign_file.read_text(encoding="utf-8"), "keep me")
                    self.assertEqual(
                        sorted(path.name for path in date_dir.iterdir()),
                        ["index.html", "notes.txt", "pat-manager.html"],
                    )


if __name__ == "__main__":
    unittest.main()
