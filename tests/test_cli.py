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

            for page_html, is_manager_page in [
                (index_html, False),
                (pat_html, True),
                (quinn_html, True),
            ]:
                lowered = page_html.lower()
                self.assertIn("<meta charset=\"utf-8\">", lowered)
                self.assertNotIn("<link", lowered)
                self.assertNotIn("http://", lowered)
                self.assertNotIn("https://", lowered)
                self.assertNotIn(" src=", lowered)
                self.assertIn("style=", lowered)
                if is_manager_page:
                    self.assertIn("<script>", lowered)
                    self.assertIn('id="copy-stuck-list"', page_html)
                    self.assertIn("navigator.clipboard", page_html)
                else:
                    self.assertNotIn("<script", lowered)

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

    def test_safe_regeneration_foreign_files_and_collision_abort(self):
        header = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,"
            "Assessment Score\n"
        )
        alice_row = (
            "Alice Adams,alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,80\n"
        )
        bob_row = (
            "Bob Brown,bob@example.com,Electrician,Quinn Manager,"
            "Assessment Completed,2026-11-29,70\n"
        )

        def write_export(path, rows):
            path.write_text(header + "".join(rows), encoding="utf-8")

        def snapshot_dir(directory):
            return {
                path.name: path.read_text(encoding="utf-8")
                for path in directory.iterdir()
            }

        def run_export_cli(export_path, out_dir, as_of="2026-11-30", config_path=None):
            return run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path or (REPO_ROOT / "config.json")),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    as_of,
                ],
                cwd=REPO_ROOT,
            )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            first_export = tmp_path / "first.csv"
            write_export(first_export, [alice_row, bob_row])
            second_export = tmp_path / "second.csv"
            write_export(second_export, [bob_row])
            out_dir = tmp_path / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            foreign_file = date_dir / "office-notes.txt"
            foreign_file.write_text("do not touch", encoding="utf-8")

            first_result = run_export_cli(first_export, out_dir)
            self.assertEqual(first_result.returncode, 0, first_result.stderr)
            self.assertTrue((date_dir / "index.html").is_file())
            self.assertTrue((date_dir / "pat-manager.html").is_file())
            self.assertTrue((date_dir / "quinn-manager.html").is_file())
            self.assertEqual(foreign_file.read_text(encoding="utf-8"), "do not touch")
            first_index = (date_dir / "index.html").read_text(encoding="utf-8")
            self.assertRegex(
                first_index, r">Foreign files</th><td[^>]*>office-notes\.txt</td>"
            )

            # A run for another As-of Date leaves the earlier folder untouched.
            other_date_result = run_export_cli(
                second_export, out_dir, as_of="2026-12-01"
            )
            self.assertEqual(other_date_result.returncode, 0, other_date_result.stderr)
            self.assertTrue((out_dir / "2026-12-01" / "index.html").is_file())
            self.assertTrue((date_dir / "pat-manager.html").is_file())
            self.assertEqual(foreign_file.read_text(encoding="utf-8"), "do not touch")
            self.assertEqual(
                (date_dir / "index.html").read_text(encoding="utf-8"), first_index
            )

            # Rerunning the same date removes stale tool-created manager pages.
            second_result = run_export_cli(second_export, out_dir)
            self.assertEqual(second_result.returncode, 0, second_result.stderr)
            self.assertFalse((date_dir / "pat-manager.html").exists())
            self.assertTrue((date_dir / "quinn-manager.html").is_file())
            self.assertEqual(foreign_file.read_text(encoding="utf-8"), "do not touch")
            rerun_index = (date_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("pat-manager.html", rerun_index)
            self.assertNotIn(">Pat Manager<", rerun_index)
            self.assertNotIn(
                "Alice Adams",
                (date_dir / "quinn-manager.html").read_text(encoding="utf-8"),
            )
            self.assertRegex(
                rerun_index, r">Foreign files</th><td[^>]*>office-notes\.txt</td>"
            )
            self.assertEqual(
                sorted(path.name for path in date_dir.iterdir()),
                ["index.html", "office-notes.txt", "quinn-manager.html"],
            )

            # A foreign file occupying an index or manager filename aborts
            # without deleting or writing anything.
            pat_export = tmp_path / "pat.csv"
            write_export(pat_export, [alice_row])
            for collided_name in ["index.html", "pat-manager.html"]:
                with self.subTest(collided_name=collided_name):
                    collision_out = tmp_path / f"collision-{collided_name}"
                    collision_dir = collision_out / "2026-11-30"
                    collision_dir.mkdir(parents=True)
                    (collision_dir / collided_name).write_text(
                        "my own file", encoding="utf-8"
                    )
                    (collision_dir / "old-manager.html").write_text(
                        "<!DOCTYPE html><html><head>"
                        f"{GENERATOR_META}"
                        "</head><body>old</body></html>",
                        encoding="utf-8",
                    )
                    before = snapshot_dir(collision_dir)

                    collision_result = run_export_cli(pat_export, collision_out)

                    self.assertNotEqual(collision_result.returncode, 0)
                    self.assertNotIn("Traceback", collision_result.stderr)
                    self.assertIn(collided_name, collision_result.stderr)
                    self.assertEqual(snapshot_dir(collision_dir), before)

            # Config, header, and As-of Date failures leave existing outputs
            # untouched.
            stable_out = tmp_path / "stable-out"
            stable_dir = stable_out / "2026-11-30"
            stable_dir.mkdir(parents=True)
            (stable_dir / "index.html").write_text("existing index", encoding="utf-8")
            (stable_dir / "existing-notes.txt").write_text("keep", encoding="utf-8")
            before_stable = snapshot_dir(stable_dir)

            bad_config = tmp_path / "bad-config.json"
            bad_config.write_text("{not json", encoding="utf-8")
            missing_header = tmp_path / "missing-header.csv"
            missing_header.write_text(
                "Candidate Name,Email\nAlice,alice@example.com\n", encoding="utf-8"
            )
            duplicate_header = tmp_path / "duplicate-header.csv"
            duplicate_header.write_text(
                header.rstrip("\n") + ", Email\n" + alice_row,
                encoding="utf-8",
            )
            empty_export = tmp_path / "empty.csv"
            empty_export.write_text("", encoding="utf-8")
            failure_cases = [
                ("config", first_export, "2026-11-30", bad_config, "not valid JSON"),
                (
                    "missing header",
                    missing_header,
                    "2026-11-30",
                    REPO_ROOT / "config.json",
                    "missing required header",
                ),
                (
                    "duplicate header",
                    duplicate_header,
                    "2026-11-30",
                    REPO_ROOT / "config.json",
                    "duplicate required header",
                ),
                (
                    "empty export",
                    empty_export,
                    "2026-11-30",
                    REPO_ROOT / "config.json",
                    "Export is empty",
                ),
                (
                    "as-of",
                    first_export,
                    "not-a-date",
                    REPO_ROOT / "config.json",
                    "--as-of",
                ),
            ]
            for label, export_path, as_of, config_path, expected_error in failure_cases:
                with self.subTest(failure=label):
                    result = run_export_cli(
                        export_path,
                        stable_out,
                        as_of=as_of,
                        config_path=config_path,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn(expected_error, result.stderr)
                    self.assertEqual(snapshot_dir(stable_dir), before_stable)

    def test_cli_golden_outputs_and_errors_unchanged_after_shared_generation_extraction(self):
        export_path = REPO_ROOT / "tests" / "fixtures" / "messy_export.csv"
        config_path = REPO_ROOT / "config.json"
        golden_dir = REPO_ROOT / "tests" / "fixtures" / "golden"

        def snapshot_dir(directory):
            return {
                path.name: path.read_text(encoding="utf-8")
                for path in directory.iterdir()
            }

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            foreign_file = date_dir / "office-notes.txt"
            foreign_file.write_text("keep me", encoding="utf-8")

            result = run_cli(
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

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(
                result.stdout,
                "Processed 35 rows: 20 Stuck Applications across 2 Hiring Managers.\n"
                f"Wrote 2 Hiring Manager page(s) and index: {date_dir / 'index.html'}\n",
            )
            self.assertEqual(
                sorted(path.name for path in date_dir.iterdir()),
                [
                    "index.html",
                    "office-notes.txt",
                    "pat-manager.html",
                    "r-d-manager-olaf.html",
                ],
            )
            for filename in [
                "index.html",
                "pat-manager.html",
                "r-d-manager-olaf.html",
            ]:
                with self.subTest(filename=filename):
                    self.assertEqual(
                        (date_dir / filename).read_text(encoding="utf-8"),
                        (golden_dir / filename).read_text(encoding="utf-8"),
                    )
            self.assertEqual(foreign_file.read_text(encoding="utf-8"), "keep me")

            before = snapshot_dir(date_dir)

            bad_as_of = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-13-01",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(bad_as_of.returncode, 1)
            self.assertEqual(bad_as_of.stdout, "")
            self.assertEqual(
                bad_as_of.stderr,
                "Error: --as-of must be an ISO date (YYYY-MM-DD), got '2026-13-01'\n",
            )
            self.assertEqual(snapshot_dir(date_dir), before)

            bad_config = tmp_path / "bad-config.json"
            bad_config.write_text(
                json.dumps(
                    {"stale_days": "seven", "as_of_date": None, "statuses": {}}
                ),
                encoding="utf-8",
            )
            bad_config_result = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(bad_config),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(bad_config_result.returncode, 1)
            self.assertEqual(bad_config_result.stdout, "")
            self.assertEqual(
                bad_config_result.stderr,
                "Error: config key stale_days must be a non-negative integer, "
                "got 'seven'\n",
            )
            self.assertEqual(snapshot_dir(date_dir), before)

            missing_export = tmp_path / "missing-export.csv"
            config_precedence = run_cli(
                [
                    str(missing_export),
                    "--config",
                    str(bad_config),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(config_precedence.returncode, 1)
            self.assertEqual(config_precedence.stdout, "")
            self.assertEqual(
                config_precedence.stderr,
                "Error: config key stale_days must be a non-negative integer, "
                "got 'seven'\n",
            )
            as_of_precedence = run_cli(
                [
                    str(missing_export),
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-13-01",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(as_of_precedence.returncode, 1)
            self.assertEqual(as_of_precedence.stdout, "")
            self.assertEqual(
                as_of_precedence.stderr,
                "Error: --as-of must be an ISO date (YYYY-MM-DD), got '2026-13-01'\n",
            )
            self.assertEqual(snapshot_dir(date_dir), before)

            missing_header = tmp_path / "missing-header.csv"
            missing_header.write_text(
                "Candidate Name,Email\nAlice,alice@example.com\n", encoding="utf-8"
            )
            missing_out = tmp_path / "missing-out"
            missing_header_result = run_cli(
                [
                    str(missing_header),
                    "--config",
                    str(config_path),
                    "--out",
                    str(missing_out),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(missing_header_result.returncode, 1)
            self.assertEqual(missing_header_result.stdout, "")
            self.assertEqual(
                missing_header_result.stderr,
                "Error: Export is missing required header(s): Job Title, "
                "Hiring Manager, Status, Status Date, Assessment Score\n",
            )
            self.assertFalse(missing_out.exists())

            collision_out = tmp_path / "collision-out"
            collision_dir = collision_out / "2026-11-30"
            collision_dir.mkdir(parents=True)
            collision_file = collision_dir / "pat-manager.html"
            collision_file.write_text("foreign", encoding="utf-8")
            collision_before = snapshot_dir(collision_dir)
            collision_result = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path),
                    "--out",
                    str(collision_out),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )
            self.assertEqual(collision_result.returncode, 1)
            self.assertEqual(collision_result.stdout, "")
            self.assertEqual(
                collision_result.stderr,
                f"Error: Output file {collision_file} already exists and was not "
                "created by stuck_report; refusing to overwrite it\n",
            )
            self.assertEqual(snapshot_dir(collision_dir), collision_before)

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
