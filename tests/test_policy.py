import datetime as dt
import unittest
from pathlib import Path

from stuck_report.config import load_config
from stuck_report.ingest import parse_export
from stuck_report.policy import evaluate
from stuck_report.render import render_index
from tests.cli_runner import REPO_ROOT


MESSY_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "messy_export.csv"
AS_OF = dt.date(2026, 11, 30)
HEADER = (
    "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score"
)


def evaluate_text(text):
    parsed = parse_export(text, as_of=AS_OF)
    config = load_config(REPO_ROOT / "config.json")
    return evaluate(parsed, config, AS_OF)


def evaluate_fixture():
    return evaluate_text(MESSY_FIXTURE.read_bytes().decode("utf-8"))


class PolicyIdentityTests(unittest.TestCase):
    def test_exact_duplicates_conflicts_and_multi_job_applications(self):
        outcome = evaluate_fixture()

        self.assertEqual(outcome.rows_read, 14)
        self.assertEqual(len(outcome.exact_duplicates), 1)
        duplicate = outcome.exact_duplicates[0]
        self.assertEqual(duplicate.line_number, 11)
        self.assertEqual(duplicate.original_line_number, 2)
        self.assertEqual(duplicate.candidate_name, "Alice Adams")
        self.assertEqual(duplicate.email, "alice@example.com")
        self.assertEqual(duplicate.job_title, "Plumber")

        self.assertEqual(len(outcome.conflicts), 1)
        conflict = outcome.conflicts[0]
        self.assertEqual([row.line_number for row in conflict.rows], [12, 13])
        self.assertEqual(
            [row.status for row in conflict.rows],
            ["Assessment Completed", "New candidate"],
        )
        self.assertEqual(conflict.rows[0].candidate_name, "Jordan Conflict")
        self.assertEqual(conflict.rows[1].email, "jordan@example.com")
        self.assertEqual(conflict.rows[1].job_title, "Plumber")
        self.assertEqual(conflict.rows[1].hiring_manager, "Pat Manager")
        self.assertEqual(conflict.rows[1].assessment_score, "80")
        self.assertEqual(conflict.rows[0].extra_values, ("EXTRA-CONTACT-KAPPA",))
        self.assertEqual(conflict.rows[1].extra_values, ("EXTRA-CONTACT-LAMBDA",))

        stuck_pairs = [(app.email, app.job_title) for app in outcome.stuck_applications]
        self.assertEqual(stuck_pairs.count(("alice@example.com", "Plumber")), 1)
        self.assertNotIn(("jordan@example.com", "Plumber"), stuck_pairs)
        self.assertFalse(
            any(app.candidate_name == "Jordan Conflict" for app in outcome.stuck_applications)
        )

        self.assertIn(("mia@example.com", "Plumber"), stuck_pairs)
        self.assertIn(("mia@example.com", "HVAC Technician"), stuck_pairs)

    def test_application_identity_trims_and_compares_case_insensitively(self):
        text = "\n".join(
            [
                HEADER,
                "Alice Display,  Alice@Example.com  ,  Plumber  ,Pat Manager,"
                "Assessment Completed,2026-11-29,80",
                "Bob One,bob@example.com,Plumber,Pat Manager,"
                "Assessment Completed,2026-11-29,80",
                "Bob Two, BOB@EXAMPLE.COM , plumber ,Pat Manager,"
                "New candidate,2026-11-22,",
            ]
        ) + "\n"

        outcome = evaluate_text(text)

        self.assertEqual(len(outcome.stuck_applications), 1)
        alice = outcome.stuck_applications[0]
        self.assertEqual(alice.email, "  Alice@Example.com  ")
        self.assertEqual(alice.job_title, "  Plumber  ")
        self.assertEqual(len(outcome.conflicts), 1)
        conflict_rows = outcome.conflicts[0].rows
        self.assertEqual([row.line_number for row in conflict_rows], [3, 4])
        self.assertEqual(conflict_rows[0].email, "bob@example.com")
        self.assertEqual(conflict_rows[1].email, " BOB@EXAMPLE.COM ")
        self.assertEqual(conflict_rows[1].job_title, " plumber ")

    def test_different_extra_column_values_make_same_application_a_conflict(self):
        header = HEADER + ",Notes"
        text = "\n".join(
            [
                header,
                "Alice Adams,alice@example.com,Plumber,Pat Manager,"
                "Assessment Completed,2026-11-29,80,EXTRA-FIRST-VALUE",
                "Alice Adams,alice@example.com,Plumber,Pat Manager,"
                "Assessment Completed,2026-11-29,80,EXTRA-SECOND-VALUE",
            ]
        ) + "\n"

        outcome = evaluate_text(text)

        self.assertEqual(outcome.exact_duplicates, [])
        self.assertEqual(len(outcome.conflicts), 1)
        self.assertEqual(
            [row.line_number for row in outcome.conflicts[0].rows], [2, 3]
        )
        self.assertEqual(outcome.stuck_applications, [])

        index_html = render_index(outcome, {})
        self.assertEqual(index_html.count("Notes"), 1)
        self.assertIn("EXTRA-FIRST-VALUE", index_html)
        self.assertIn("EXTRA-SECOND-VALUE", index_html)

    def test_manager_seen_only_on_conflicting_application_is_zero_stuck(self):
        text = "\n".join(
            [
                HEADER,
                "Alice Adams,alice@example.com,Plumber,Conflict Only Manager,"
                "Assessment Completed,2026-11-29,80",
                "Alice Adams,alice@example.com,Plumber,Conflict Only Manager,"
                "New candidate,2026-11-22,80",
            ]
        ) + "\n"

        outcome = evaluate_text(text)

        self.assertEqual(len(outcome.conflicts), 1)
        self.assertEqual(outcome.hiring_manager_lists, [])
        self.assertEqual(outcome.zero_stuck_hiring_managers, ["Conflict Only Manager"])


if __name__ == "__main__":
    unittest.main()
