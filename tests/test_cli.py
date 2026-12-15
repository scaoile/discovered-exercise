import html
import json
import re
import tempfile
import unittest
from pathlib import Path

from tests.cli_runner import REPO_ROOT, run_cli


GENERATOR_META = '<meta name="generator" content="stuck-report">'


class CliAcceptanceTests(unittest.TestCase):
    def test_valid_export_generates_manager_pages_and_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = tmp_path / "export.csv"
            export_path.write_text(
                "\n".join(
                    [
                        "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score",
                        "Alice Adams,alice@example.com,Plumber,Pat Manager,Assessment Completed,2026-11-29,80",
                        "Bob Brown,bob@example.com,Electrician,Pat Manager,New candidate,2026-11-22,",
                        "Carol Clark,carol@example.com,HVAC Technician,Pat Manager,New candidate,2026-11-23,",
                        "Dan Diaz,dan@example.com,Plumber,Quinn Manager,Interview Requested,2026-11-30,65",
                        "Eve Evans,eve@example.com,Plumber,Quinn Manager,Rejected,2026-11-01,",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            config_path = tmp_path / "config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "stale_days": 7,
                        "as_of_date": "2026-11-30",
                        "statuses": {
                            "New candidate": {
                                "stuck": "stale",
                                "action": "Contact candidate and send assessment, or close if no longer active",
                            },
                            "Assessment Completed": {
                                "stuck": "immediate",
                                "action": "Call candidate to schedule interview",
                            },
                            "Interview Requested": {
                                "stuck": "immediate",
                                "action": "Follow up on the interview invitation and help them book",
                            },
                            "Rejected": {"stuck": "never", "action": None},
                        },
                    }
                ),
                encoding="utf-8",
            )
            out_dir = tmp_path / "out"

            result = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                ],
                cwd=REPO_ROOT,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)

            date_dir = out_dir / "2026-11-30"
            index_path = date_dir / "index.html"
            pat_path = date_dir / "pat-manager.html"
            quinn_path = date_dir / "quinn-manager.html"

            self.assertTrue(index_path.is_file())
            self.assertTrue(pat_path.is_file())
            self.assertTrue(quinn_path.is_file())
            self.assertEqual(
                sorted(p.name for p in date_dir.iterdir()),
                ["index.html", "pat-manager.html", "quinn-manager.html"],
            )

            self.assertIn(str(index_path), result.stdout)
            self.assertIn("Stuck Applications", result.stdout)

            index_html = index_path.read_text(encoding="utf-8")
            self.assertIn(GENERATOR_META, index_html)
            self.assertIn('href="pat-manager.html"', index_html)
            self.assertIn('href="quinn-manager.html"', index_html)
            self.assertIn("2026-11-30", index_html)
            self.assertIn("Run Summary", index_html)
            self.assertIn("Stuck Applications", index_html)
            self.assertIn("Hiring Manager", index_html)

            pat_html = pat_path.read_text(encoding="utf-8")
            self.assertIn(GENERATOR_META, pat_html)
            self.assertIn("Pat Manager", pat_html)
            self.assertIn("2026-11-30", pat_html)
            for column in [
                "Candidate",
                "Email",
                "Job Title",
                "Status",
                "Stuck Reason",
                "Days Stuck",
                "Suggested Next Action",
                "Assessment Score",
            ]:
                self.assertIn(column, pat_html)
            self.assertIn("Alice Adams", pat_html)
            self.assertIn("alice@example.com", pat_html)
            self.assertIn("Plumber", pat_html)
            self.assertIn("Assessment Completed", pat_html)
            self.assertIn("Immediate follow-up required", pat_html)
            self.assertIn("Call candidate to schedule interview", pat_html)
            self.assertIn(">80<", pat_html)
            self.assertIn("Bob Brown", pat_html)
            self.assertIn("New candidate", pat_html)
            self.assertIn("Stale for 8 days in status (threshold: 7 days)", pat_html)
            self.assertIn("Contact candidate and send assessment, or close if no longer active", pat_html)
            self.assertIn(">8<", pat_html)
            self.assertNotIn("Carol Clark", pat_html)
            self.assertNotIn("Eve Evans", pat_html)

            bob_row = re.search(r"<tr>.*?Bob Brown.*?</tr>", pat_html, re.S)
            self.assertIsNotNone(bob_row)
            bob_cells = [
                html.unescape(cell)
                for cell in re.findall(r"<td[^>]*>(.*?)</td>", bob_row.group(0), re.S)
            ]
            self.assertEqual(bob_cells[-1], "")

            quinn_html = quinn_path.read_text(encoding="utf-8")
            self.assertIn("Dan Diaz", quinn_html)
            self.assertIn("Interview Requested", quinn_html)
            self.assertIn("Follow up on the interview invitation and help them book", quinn_html)
            self.assertIn(">65<", quinn_html)
            self.assertNotIn("Eve Evans", quinn_html)

            for page_html in [index_html, pat_html, quinn_html]:
                lowered = page_html.lower()
                self.assertIn("<meta charset=\"utf-8\">", lowered)
                self.assertNotIn("<script", lowered)
                self.assertNotIn("<link", lowered)
                self.assertNotIn("http://", lowered)
                self.assertNotIn("https://", lowered)
                self.assertNotIn(" src=", lowered)
                self.assertIn("style=", lowered)

    def test_empty_header_only_and_malformed_row_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = REPO_ROOT / "config.json"
            header = "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score\n"

            def run_case(export_path, out_dir):
                return run_cli(
                    [
                        str(export_path),
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                        "--as-of",
                        "2026-11-30",
                    ],
                    cwd=REPO_ROOT,
                )

            for label, content in [
                ("zero-byte", ""),
                ("whitespace-only", "   \n\t\n"),
            ]:
                with self.subTest(label=label):
                    export_path = tmp_path / f"{label}.csv"
                    export_path.write_text(content, encoding="utf-8")
                    out_dir = tmp_path / f"out-{label}"

                    result = run_case(export_path, out_dir)

                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn("empty", result.stderr.lower())
                    self.assertFalse(out_dir.exists())

            header_only = tmp_path / "header-only.csv"
            header_only.write_text(header, encoding="utf-8")
            header_only_out = tmp_path / "out-header-only"
            result = run_case(header_only, header_only_out)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            header_only_dir = header_only_out / "2026-11-30"
            self.assertEqual(
                [path.name for path in header_only_dir.iterdir()], ["index.html"]
            )
            header_only_index = (header_only_dir / "index.html").read_text(
                encoding="utf-8"
            )
            self.assertIn(GENERATOR_META, header_only_index)
            self.assertRegex(
                header_only_index,
                r">Rows read</th><td[^>]*>0</td>",
            )
            self.assertRegex(
                header_only_index,
                r">Stuck Applications</th><td[^>]*>0</td>",
            )

            messy_out = tmp_path / "out-messy"
            result = run_case(
                REPO_ROOT / "tests" / "fixtures" / "messy_export.csv", messy_out
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            messy_dir = messy_out / "2026-11-30"
            self.assertTrue((messy_dir / "index.html").is_file())
            self.assertTrue((messy_dir / "pat-manager.html").is_file())
            messy_index = (messy_dir / "index.html").read_text(encoding="utf-8")
            pat_html = (messy_dir / "pat-manager.html").read_text(encoding="utf-8")
            self.assertIn("Alice Adams", pat_html)
            self.assertIn("Immediate No Date", pat_html)
            self.assertIn(">unknown<", pat_html)
            self.assertNotIn("Stale No Date", pat_html)
            self.assertNotIn("Nora No Manager", pat_html)
            self.assertNotIn("Unknown Status", pat_html)
            self.assertNotIn("broken-row@example.com", pat_html)
            self.assertIn("Malformed", messy_index)
            self.assertIn("Line 26", messy_index)
            self.assertIn("expected 8 fields, found 6", messy_index)
            self.assertIn("broken-row@example.com", messy_index)
            self.assertIn("Exceptions: Missing Hiring Manager", messy_index)
            self.assertIn("Exceptions: Missing Status Date", messy_index)
            self.assertIn("Exceptions: Invalid or Ambiguous Status Date", messy_index)
            self.assertIn("Exceptions: Unknown Status", messy_index)
            self.assertIn("Nora No Manager", messy_index)
            self.assertIn("Stale No Date", messy_index)
            self.assertIn(">Unknown Status<", messy_index)

            for label, malformed_line in [
                (
                    "bad quote",
                    'Alice Adams,alice@example.com,Plumber,Pat Manager,"Assessment"Completed,2026-11-29,80\n',
                ),
                (
                    "unclosed quote",
                    'Alice Adams,alice@example.com,Plumber,Pat Manager,"Assessment Completed,2026-11-29,80\n',
                ),
            ]:
                with self.subTest(label=label):
                    unparseable = tmp_path / f"unparseable-{label.replace(' ', '-')}.csv"
                    unparseable.write_text(
                        header
                        + malformed_line
                        + "Bob Brown,bob@example.com,Electrician,Pat Manager,New candidate,2026-11-22,\n",
                        encoding="utf-8",
                    )
                    unparseable_out = tmp_path / f"out-unparseable-{label.replace(' ', '-')}"
                    result = run_case(unparseable, unparseable_out)

                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    unparseable_dir = unparseable_out / "2026-11-30"
                    unparseable_index = (unparseable_dir / "index.html").read_text(
                        encoding="utf-8"
                    )
                    self.assertIn("Line 2", unparseable_index)
                    self.assertIn("Malformed", unparseable_index)
                    self.assertIn(
                        "Bob Brown",
                        (unparseable_dir / "pat-manager.html").read_text(
                            encoding="utf-8"
                        ),
                    )

    def test_non_string_stuck_kind_is_a_plain_english_config_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = tmp_path / "export.csv"
            export_path.write_text(
                "\n".join(
                    [
                        "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score",
                        "Alice Adams,alice@example.com,Plumber,Pat Manager,Assessment Completed,2026-11-29,80",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            config_path = tmp_path / "config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "stale_days": 7,
                        "as_of_date": "2026-11-30",
                        "statuses": {
                            "Assessment Completed": {
                                "stuck": [],
                                "action": "Call candidate to schedule interview",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            out_dir = tmp_path / "out"

            result = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                ],
                cwd=REPO_ROOT,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("Assessment Completed", result.stderr)
            self.assertIn("stuck", result.stderr.lower())
            self.assertFalse(out_dir.exists())


if __name__ == "__main__":
    unittest.main()
