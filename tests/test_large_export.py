import csv
import re
import tempfile
import time
import unittest
from pathlib import Path

from tests.cli_runner import REPO_ROOT, run_cli


HEADER = [
    "Candidate Name",
    "Email",
    "Job Title",
    "Hiring Manager",
    "Status",
    "Status Date",
    "Assessment Score",
]

AS_OF = "2026-11-30"
STUCK_HIRING_MANAGERS = [f"Manager {index:02d}" for index in range(1, 11)]
ZERO_STUCK_HIRING_MANAGER = "Manager Zero"

EXPECTED_ROWS_READ = 50_000
EXPECTED_EXACT_DUPLICATES = 3_000
EXPECTED_CONFLICTS = 1_500
EXPECTED_STUCK_APPLICATIONS = 24_500
EXPECTED_HIRING_MANAGER_PAGES = 10
EXPECTED_ZERO_STUCK_HIRING_MANAGERS = 1
EXPECTED_HIRING_MANAGER_01_STUCK = 2_350
EXPECTED_HIRING_MANAGER_02_STUCK = 3_350
EXPECTED_HIRING_MANAGER_01_UNKNOWN_DAYS = 150
EXPECTED_MISSING_HIRING_MANAGERS = 2_000
EXPECTED_MISSING_STATUS_DATES = 2_500
EXPECTED_INVALID_STATUS_DATES = 2_000
EXPECTED_UNKNOWN_STATUSES = 2_000
EXPECTED_DATA_NOTES = 4_000


def _row(
    name,
    email,
    job_title,
    hiring_manager,
    status,
    status_date,
    score="",
):
    return [name, email, job_title, hiring_manager, status, status_date, score]


def _build_large_export_rows():
    """Build 50,000 deterministic rows with independently countable outcomes.

    Layout (50,000 parsed rows total, As-of Date 2026-11-30, stale > 7 days):
      - 20,000 stuck rows (1,000 stale New candidate, 500 immediate
        Assessment Completed, 300 immediate Interview Requested, and 200 stale
        Offer Sent per each of 10 Hiring Managers).
      - 11,500 non-stuck rows (6,500 fresh New candidate exactly at the 7-day
        boundary for Manager 01, 5,000 Rejected for Manager Zero).
      - 4,000 Data Note rows (2,000 immediate Assessment Completed with blank
        scores across the 10 Hiring Managers, 2,000 fresh New candidate rows with
        scores for Manager Zero).
      - 3,000 exact duplicates copied from the first 3,000 stuck rows.
      - 3,000 rows forming 1,500 conflicting two-row Applications.
      - 2,000 missing-Hiring-Manager rows.
      - 2,500 missing-Status-Date rows (1,500 immediate stuck with unknown
        days, 1,000 stale-only exception rows).
      - 2,000 invalid-Status-Date rows (1,000 immediate stuck with unknown
        days, 1,000 stale-only exception rows).
      - 2,000 unknown-Status rows.
    """
    rows = []
    first_stuck_rows = []
    sequence = 0

    def add_stuck_row(manager, status, status_date, score):
        nonlocal sequence
        sequence += 1
        row = _row(
            f"Stuck Candidate {sequence:05d}",
            f"stuck{sequence:05d}@example.com",
            ("Plumber", "Electrician", "HVAC Technician")[sequence % 3],
            manager,
            status,
            status_date,
            score,
        )
        rows.append(row)
        if len(first_stuck_rows) < EXPECTED_EXACT_DUPLICATES:
            first_stuck_rows.append(list(row))

    for manager in STUCK_HIRING_MANAGERS:
        for _ in range(1_000):
            add_stuck_row(manager, "New candidate", "2026-11-01", "")
        for _ in range(500):
            add_stuck_row(manager, "Assessment Completed", "2026-11-29", "80")
        for _ in range(300):
            add_stuck_row(manager, "Interview Requested", "2026-11-28", "70")
        for _ in range(200):
            add_stuck_row(manager, "Offer Sent", "2026-11-10", "")

    for index in range(6_500):
        rows.append(
            _row(
                f"Fresh Candidate {index:05d}",
                f"fresh{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[0],
                "New candidate",
                "2026-11-23",
                "",
            )
        )
    for index in range(5_000):
        rows.append(
            _row(
                f"Rejected Candidate {index:05d}",
                f"rejected{index:05d}@example.com",
                "Electrician",
                ZERO_STUCK_HIRING_MANAGER,
                "Rejected",
                "2026-11-01",
                "",
            )
        )

    note_sequence = 0
    for manager in STUCK_HIRING_MANAGERS:
        for _ in range(200):
            note_sequence += 1
            rows.append(
                _row(
                    f"Blank Score Note {note_sequence:05d}",
                    f"note-a{note_sequence:05d}@example.com",
                    "Plumber",
                    manager,
                    "Assessment Completed",
                    "2026-11-29",
                    "",
                )
            )
    for index in range(2_000):
        rows.append(
            _row(
                f"Early Score Note {index:05d}",
                f"note-b{index:05d}@example.com",
                "HVAC Technician",
                ZERO_STUCK_HIRING_MANAGER,
                "New candidate",
                "2026-11-29",
                "55",
            )
        )

    for duplicate in first_stuck_rows:
        rows.append(list(duplicate))

    for index in range(EXPECTED_CONFLICTS):
        rows.append(
            _row(
                f"Conflict Candidate {index:05d}",
                f"conflict{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[-1],
                "New candidate",
                "2026-11-20",
                "",
            )
        )
        rows.append(
            _row(
                f"Conflict Candidate {index:05d}",
                f"conflict{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[-1],
                "Interview Requested",
                "2026-11-25",
                "70",
            )
        )

    for index in range(EXPECTED_MISSING_HIRING_MANAGERS):
        rows.append(
            _row(
                f"Missing Manager {index:05d}",
                f"missing-manager{index:05d}@example.com",
                "Electrician",
                "",
                "Assessment Completed",
                "2026-11-29",
                "80",
            )
        )

    missing_date_sequence = 0
    for manager in STUCK_HIRING_MANAGERS:
        for _ in range(150):
            missing_date_sequence += 1
            rows.append(
                _row(
                    f"Immediate Missing Date {missing_date_sequence:05d}",
                    f"missing-date-immediate{missing_date_sequence:05d}@example.com",
                    "Plumber",
                    manager,
                    "Assessment Completed",
                    "",
                    "80",
                )
            )
    for index in range(1_000):
        rows.append(
            _row(
                f"Stale Missing Date {index:05d}",
                f"missing-date-stale{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[0],
                "New candidate",
                "",
                "",
            )
        )

    for index in range(1_000):
        rows.append(
            _row(
                f"Immediate Invalid Date {index:05d}",
                f"invalid-date-immediate{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[1],
                "Assessment Completed",
                "2026-02-30",
                "80",
            )
        )
    for index in range(1_000):
        rows.append(
            _row(
                f"Stale Invalid Date {index:05d}",
                f"invalid-date-stale{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[2],
                "New candidate",
                "not-a-date",
                "",
            )
        )

    for index in range(EXPECTED_UNKNOWN_STATUSES):
        rows.append(
            _row(
                f"Unknown Status {index:05d}",
                f"unknown-status{index:05d}@example.com",
                "Plumber",
                STUCK_HIRING_MANAGERS[3],
                "Mystery Status",
                "2026-11-29",
                "70",
            )
        )

    assert len(rows) == EXPECTED_ROWS_READ, len(rows)
    return rows


def _write_export(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)


class LargeExportAcceptanceTests(unittest.TestCase):
    def test_large_export_50000_rows_completes_with_expected_counts_and_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = tmp_path / "large_export.csv"
            rows = _build_large_export_rows()
            _write_export(export_path, rows)
            out_dir = tmp_path / "out"

            start = time.perf_counter()
            result = run_cli(
                [
                    str(export_path),
                    "--config",
                    str(REPO_ROOT / "config.json"),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    AS_OF,
                ],
                cwd=REPO_ROOT,
            )
            elapsed = time.perf_counter() - start

            print(
                f"\n[large-export] {len(rows)} rows completed with exit "
                f"{result.returncode} in {elapsed:.2f}s"
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertGreater(elapsed, 0.0)

            date_dir = out_dir / AS_OF
            index_path = date_dir / "index.html"
            self.assertTrue(index_path.is_file())

            expected_filenames = ["index.html"] + [
                f"manager-{index:02d}.html" for index in range(1, 11)
            ]
            self.assertEqual(
                sorted(path.name for path in date_dir.iterdir()),
                expected_filenames,
            )

            index_html = index_path.read_text(encoding="utf-8")
            expected_counts = {
                "Rows read": EXPECTED_ROWS_READ,
                "Exact Duplicates dropped": EXPECTED_EXACT_DUPLICATES,
                "Conflicts": EXPECTED_CONFLICTS,
                "Missing Hiring Manager Exceptions": EXPECTED_MISSING_HIRING_MANAGERS,
                "Missing Status Date Exceptions": EXPECTED_MISSING_STATUS_DATES,
                "Invalid or Ambiguous Status Date Exceptions": EXPECTED_INVALID_STATUS_DATES,
                "Unknown Status Exceptions": EXPECTED_UNKNOWN_STATUSES,
                "Malformed Row Exceptions": 0,
                "Stuck Applications": EXPECTED_STUCK_APPLICATIONS,
                "Hiring Managers with Stuck Applications": EXPECTED_HIRING_MANAGER_PAGES,
                "Hiring Manager pages generated": EXPECTED_HIRING_MANAGER_PAGES,
                "Zero-stuck Hiring Managers": EXPECTED_ZERO_STUCK_HIRING_MANAGERS,
                "Data Notes": EXPECTED_DATA_NOTES,
            }
            for label, count in expected_counts.items():
                self.assertRegex(
                    index_html,
                    rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                )
            self.assertRegex(
                index_html,
                r">Ignored extra columns</th><td[^>]*>None</td>",
            )
            self.assertRegex(
                index_html,
                r">Foreign files</th><td[^>]*>None</td>",
            )

            for manager in STUCK_HIRING_MANAGERS:
                slug = manager.lower().replace(" ", "-")
                self.assertIn(f'href="{slug}.html"', index_html)
            self.assertIn(
                f"<h2>No stuck candidates this week</h2>\n"
                f"<ul><li>{ZERO_STUCK_HIRING_MANAGER}</li></ul>",
                index_html,
            )

            manager_01_html = (date_dir / "manager-01.html").read_text(
                encoding="utf-8"
            )
            self.assertEqual(
                manager_01_html.count("<tr>"),
                EXPECTED_HIRING_MANAGER_01_STUCK + 1,
            )
            self.assertEqual(
                manager_01_html.count(">unknown<"),
                EXPECTED_HIRING_MANAGER_01_UNKNOWN_DAYS,
            )
            manager_02_html = (date_dir / "manager-02.html").read_text(
                encoding="utf-8"
            )
            self.assertEqual(
                manager_02_html.count("<tr>"),
                EXPECTED_HIRING_MANAGER_02_STUCK + 1,
            )

            self.assertIn(
                f"Processed {EXPECTED_ROWS_READ} rows: "
                f"{EXPECTED_STUCK_APPLICATIONS} Stuck Applications across "
                f"{EXPECTED_HIRING_MANAGER_PAGES} Hiring Managers.",
                result.stdout,
            )
            self.assertIn(
                f"Wrote {EXPECTED_HIRING_MANAGER_PAGES} Hiring Manager page(s)",
                result.stdout,
            )


if __name__ == "__main__":
    unittest.main()
