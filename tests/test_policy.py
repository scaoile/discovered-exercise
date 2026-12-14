import datetime as dt
import unittest
from pathlib import Path

from stuck_report.config import load_config
from stuck_report.ingest import parse_export
from stuck_report.policy import evaluate
from tests.cli_runner import REPO_ROOT


MESSY_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "messy_export.csv"
AS_OF = dt.date(2026, 11, 30)


class PolicyEvaluationAcceptanceTests(unittest.TestCase):
    def test_stuck_rules_reasons_data_notes_zero_stuck_and_sorting(self):
        parsed = parse_export(
            MESSY_FIXTURE.read_text(encoding="utf-8-sig"), as_of=AS_OF
        )
        config = load_config(REPO_ROOT / "config.json")

        outcome = evaluate(parsed, config, AS_OF)

        self.assertEqual(
            [manager_list.hiring_manager for manager_list in outcome.hiring_manager_lists],
            ["Pat Manager"],
        )
        self.assertEqual(outcome.zero_stuck_hiring_managers, ["Quinn Manager"])

        pat_applications = outcome.hiring_manager_lists[0].applications
        by_candidate_and_job_title = {
            (application.candidate_name, application.job_title): application
            for application in pat_applications
        }

        self.assertNotIn(
            ("Boundary Seven", "Plumber"), by_candidate_and_job_title
        )

        boundary_eight = by_candidate_and_job_title[("Boundary Eight", "Plumber")]
        self.assertEqual(boundary_eight.days_stuck, 8)
        self.assertIn(
            "Stale for 8 days in status (threshold: 7 days)",
            boundary_eight.stuck_reason,
        )
        self.assertNotIn("Immediate", boundary_eight.stuck_reason)

        both_reasons = by_candidate_and_job_title[("Both Reasons", "Plumber")]
        self.assertEqual(both_reasons.days_stuck, 10)
        self.assertIn("Immediate follow-up required", both_reasons.stuck_reason)
        self.assertIn(
            "Stale for 10 days in status (threshold: 7 days)",
            both_reasons.stuck_reason,
        )

        immediate_with_known_date = by_candidate_and_job_title[
            ("Alice Adams", "Plumber")
        ]
        self.assertEqual(immediate_with_known_date.days_stuck, 1)
        self.assertIn("Immediate follow-up required", immediate_with_known_date.stuck_reason)
        self.assertNotIn("Stale", immediate_with_known_date.stuck_reason)

        missing_score = by_candidate_and_job_title[("Missing Score", "Plumber")]
        self.assertEqual(missing_score.status, "Assessment Completed")
        self.assertEqual(missing_score.assessment_score, "")

        send_score = by_candidate_and_job_title[("Send Score", "Plumber")]
        self.assertEqual(send_score.status, "Send Assessment")
        self.assertEqual(send_score.assessment_score, "40")

        all_stuck_names = {
            application.candidate_name for application in outcome.stuck_applications
        }
        self.assertNotIn("New Score", all_stuck_names)
        self.assertNotIn("Boundary Seven", all_stuck_names)

        notes_by_candidate = {note.candidate_name: note for note in outcome.data_notes}
        self.assertEqual(
            set(notes_by_candidate), {"Missing Score", "New Score", "Send Score"}
        )
        self.assertIn(
            "blank Assessment Score",
            notes_by_candidate["Missing Score"].message,
        )
        self.assertIn("Assessment Score", notes_by_candidate["New Score"].message)
        self.assertIn("Assessment Score", notes_by_candidate["Send Score"].message)

        self.assertEqual(
            [
                (application.candidate_name, application.job_title)
                for application in pat_applications
            ],
            [
                ("Both Reasons", "Plumber"),
                ("Bob Brown", "Electrician"),
                ("Boundary Eight", "Plumber"),
                ("Send Score", "Plumber"),
                ("Alice Adams", "Plumber"),
                ("Dana Date", "Plumber"),
                ("Evan Example", "Plumber"),
                ("adam ant", "Plumber"),
                ("Missing Score", "Plumber"),
                ("Tie Break", "Electrician"),
                ("Tie Break", "Plumber"),
                ("Zara Zed", "Plumber"),
                ("Frank Future", "Plumber"),
                ("Gina Guess", "Plumber"),
                ("Hank Holiday", "Plumber"),
                ("Iris Invalid", "Plumber"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
