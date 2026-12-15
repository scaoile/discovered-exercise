import datetime as dt
import unittest
from pathlib import Path

from stuck_report.config import load_config
from stuck_report.ingest import parse_export
from stuck_report.policy import evaluate
from stuck_report.render import build_hiring_manager_filenames, render_index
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


class PolicyEvaluationAcceptanceTests(unittest.TestCase):
    def test_missing_manager_dates_and_unknown_statuses_are_exceptions(self):
        outcome = evaluate_fixture()

        missing_hiring_managers = {
            exception.candidate_name: exception
            for exception in outcome.missing_hiring_managers
        }
        self.assertEqual(
            set(missing_hiring_managers),
            {"Nora No Manager", 'Léa <NoManager> & "Quoted"'},
        )
        missing_hiring_manager = missing_hiring_managers["Nora No Manager"]
        self.assertEqual(missing_hiring_manager.line_number, 27)
        self.assertEqual(missing_hiring_manager.email, "nora@example.com")
        self.assertEqual(missing_hiring_manager.job_title, "Plumber")
        self.assertEqual(missing_hiring_manager.hiring_manager, "")
        self.assertEqual(missing_hiring_manager.status, "Assessment Completed")
        self.assertIn("Hiring Manager", missing_hiring_manager.reason)
        self.assertIn("blank", missing_hiring_manager.reason.lower())

        unknown_statuses = {
            exception.candidate_name: exception
            for exception in outcome.unknown_statuses
        }
        self.assertEqual(
            set(unknown_statuses),
            {"Unknown Status", 'Éxc <eption> & "Quoted"'},
        )
        unknown_status = unknown_statuses["Unknown Status"]
        self.assertEqual(unknown_status.line_number, 30)
        self.assertEqual(unknown_status.email, "unknown@example.com")
        self.assertEqual(unknown_status.job_title, "Plumber")
        self.assertEqual(unknown_status.hiring_manager, "Quinn Manager")
        self.assertEqual(unknown_status.status, "Enigma Status")
        self.assertIn("Unknown Status", unknown_status.reason)
        self.assertIn("Enigma Status", unknown_status.reason)

        missing_dates = {
            exception.candidate_name: exception
            for exception in outcome.missing_status_dates
        }
        self.assertEqual(set(missing_dates), {"Immediate No Date", "Stale No Date"})
        immediate_missing = missing_dates["Immediate No Date"]
        self.assertEqual(immediate_missing.line_number, 28)
        self.assertEqual(immediate_missing.email, "immediate-nodate@example.com")
        self.assertEqual(immediate_missing.job_title, "Plumber")
        self.assertEqual(immediate_missing.hiring_manager, "Pat Manager")
        self.assertEqual(immediate_missing.status, "Assessment Completed")
        self.assertIn("Status Date", immediate_missing.reason)
        self.assertIn("missing", immediate_missing.reason.lower())
        self.assertIn("immediate", immediate_missing.reason.lower())

        stale_missing = missing_dates["Stale No Date"]
        self.assertEqual(stale_missing.line_number, 29)
        self.assertEqual(stale_missing.email, "stale-nodate@example.com")
        self.assertEqual(stale_missing.job_title, "Plumber")
        self.assertEqual(stale_missing.hiring_manager, "Pat Manager")
        self.assertEqual(stale_missing.status, "New candidate")
        self.assertIn("Status Date", stale_missing.reason)
        self.assertIn("missing", stale_missing.reason.lower())
        self.assertIn("stale", stale_missing.reason.lower())

        invalid_dates = {
            exception.candidate_name: exception
            for exception in outcome.invalid_status_dates
        }
        self.assertEqual(
            set(invalid_dates),
            {"Frank Future", "Gina Guess", "Hank Holiday", "Iris Invalid"},
        )
        self.assertIn("future", invalid_dates["Frank Future"].reason)
        self.assertIn("day-first", invalid_dates["Gina Guess"].reason)
        self.assertIn("invalid calendar date", invalid_dates["Hank Holiday"].reason)
        self.assertIn(
            "unsupported Status Date format", invalid_dates["Iris Invalid"].reason
        )
        self.assertEqual(invalid_dates["Frank Future"].status_date_raw, "12/01/2026")

        pat_applications = {
            application.candidate_name: application
            for hiring_manager_list in outcome.hiring_manager_lists
            if hiring_manager_list.hiring_manager == "Pat Manager"
            for application in hiring_manager_list.applications
        }
        immediate_application = pat_applications["Immediate No Date"]
        self.assertEqual(immediate_application.status, "Assessment Completed")
        self.assertIsNone(immediate_application.days_stuck)
        self.assertIn("Immediate follow-up required", immediate_application.stuck_reason)
        self.assertNotIn("stale", immediate_application.stuck_reason.lower())
        invalid_date_application = pat_applications["Frank Future"]
        self.assertIsNone(invalid_date_application.days_stuck)
        self.assertIn(
            "Immediate follow-up required", invalid_date_application.stuck_reason
        )
        self.assertNotIn("Stale No Date", pat_applications)
        self.assertNotIn("Nora No Manager", pat_applications)
        self.assertNotIn("Unknown Status", pat_applications)

        stuck_names = {
            application.candidate_name for application in outcome.stuck_applications
        }
        self.assertNotIn("Stale No Date", stuck_names)
        self.assertNotIn("Nora No Manager", stuck_names)
        self.assertNotIn("Unknown Status", stuck_names)

    def test_stuck_rules_reasons_data_notes_zero_stuck_and_sorting(self):
        parsed = parse_export(
            MESSY_FIXTURE.read_text(encoding="utf-8-sig"), as_of=AS_OF
        )
        config = load_config(REPO_ROOT / "config.json")

        outcome = evaluate(parsed, config, AS_OF)

        self.assertEqual(
            [manager_list.hiring_manager for manager_list in outcome.hiring_manager_lists],
            ["Pat Manager", 'R&D <Manager> "Ölaf"'],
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
            set(notes_by_candidate),
            {
                "Missing Score",
                "New Score",
                "Send Score",
                'Nöte <Score> & "Mismatch"',
            },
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
                ("Mia Multi", "HVAC Technician"),
                ("Send Score", "Plumber"),
                ("Alice Adams", "Plumber"),
                ("Dana Date", "Plumber"),
                ("Evan Example", "Plumber"),
                ("Mia Multi", "Plumber"),
                ("adam ant", "Plumber"),
                ("Missing Score", "Plumber"),
                ("Tie Break", "Electrician"),
                ("Tie Break", "Plumber"),
                ("Zara Zed", "Plumber"),
                ("Frank Future", "Plumber"),
                ("Gina Guess", "Plumber"),
                ("Hank Holiday", "Plumber"),
                ("Immediate No Date", "Plumber"),
                ("Iris Invalid", "Plumber"),
            ],
        )


class PolicyExceptionReportingTests(unittest.TestCase):
    def test_row_can_appear_in_multiple_exception_categories(self):
        text = "\n".join(
            [
                HEADER,
                "Mystery Row,mystery@example.com,Plumber,,Mystery Status,,",
            ]
        ) + "\n"

        outcome = evaluate_text(text)

        self.assertEqual(
            [exception.line_number for exception in outcome.missing_hiring_managers],
            [2],
        )
        self.assertEqual(
            [exception.line_number for exception in outcome.unknown_statuses],
            [2],
        )
        self.assertEqual(
            [exception.line_number for exception in outcome.missing_status_dates],
            [2],
        )
        self.assertEqual(outcome.stuck_applications, [])
        self.assertEqual(outcome.hiring_manager_lists, [])
        self.assertEqual(outcome.zero_stuck_hiring_managers, [])

    def test_managers_seen_only_on_exception_rows_are_zero_stuck(self):
        text = "\n".join(
            [
                HEADER,
                "Unknown Only,unknown-only@example.com,Plumber,Uma Manager,"
                "Mystery Status,2026-11-29,",
                "Stale No Date,stale-only@example.com,Plumber,Vera Manager,"
                "New candidate,,",
            ]
        ) + "\n"

        outcome = evaluate_text(text)

        self.assertEqual(len(outcome.unknown_statuses), 1)
        self.assertEqual(len(outcome.missing_status_dates), 1)
        self.assertEqual(outcome.stuck_applications, [])
        self.assertEqual(
            outcome.zero_stuck_hiring_managers, ["Uma Manager", "Vera Manager"]
        )

    def test_index_groups_exceptions_with_details_and_summary_counts(self):
        outcome = evaluate_fixture()

        hiring_manager_filenames = build_hiring_manager_filenames(
            outcome.hiring_manager_lists
        )
        index_html = render_index(outcome, hiring_manager_filenames)

        sections = {
            "Exceptions: Missing Hiring Manager": ["Nora No Manager", ">27<", "blank"],
            "Exceptions: Missing Status Date": [
                "Immediate No Date",
                "Stale No Date",
                ">28<",
                ">29<",
            ],
            "Exceptions: Invalid or Ambiguous Status Date": [
                "Frank Future",
                "Gina Guess",
                "Hank Holiday",
                "Iris Invalid",
            ],
            "Exceptions: Unknown Status": ["Unknown Status", "Enigma Status", ">30<"],
        }
        for heading, expected_fragments in sections.items():
            with self.subTest(heading=heading):
                self.assertEqual(index_html.count(f"<h2>{heading}</h2>"), 1)
                section = index_html.split(f"<h2>{heading}</h2>", 1)[1].split(
                    "<h2>", 1
                )[0]
                for fragment in expected_fragments:
                    self.assertIn(fragment, section)
        self.assertRegex(
            index_html,
            r">Missing Hiring Manager Exceptions</th><td[^>]*>2</td>",
        )
        self.assertRegex(
            index_html,
            r">Missing Status Date Exceptions</th><td[^>]*>2</td>",
        )
        self.assertRegex(
            index_html,
            r">Invalid or Ambiguous Status Date Exceptions</th><td[^>]*>4</td>",
        )
        self.assertRegex(
            index_html,
            r">Unknown Status Exceptions</th><td[^>]*>2</td>",
        )


class PolicyIdentityTests(unittest.TestCase):
    def test_exact_duplicates_conflicts_and_multi_job_applications(self):
        outcome = evaluate_fixture()

        self.assertEqual(outcome.rows_read, 35)
        self.assertEqual(len(outcome.exact_duplicates), 2)
        duplicate = outcome.exact_duplicates[0]
        self.assertEqual(duplicate.line_number, 11)
        self.assertEqual(duplicate.original_line_number, 2)
        self.assertEqual(duplicate.candidate_name, "Alice Adams")
        self.assertEqual(duplicate.email, "alice@example.com")
        self.assertEqual(duplicate.job_title, "Plumber")

        self.assertEqual(len(outcome.conflicts), 2)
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
        self.assertEqual(index_html.count(">Notes<"), 1)
        self.assertIn("EXTRA-FIRST-VALUE", index_html)
        self.assertIn("EXTRA-SECOND-VALUE", index_html)

    def test_manager_seen_only_on_conflicting_application_is_not_zero_stuck(self):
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
        self.assertEqual(outcome.zero_stuck_hiring_managers, [])

        index_html = render_index(outcome, {})
        zero_stuck_section = index_html.split(
            "<h2>No stuck candidates this week</h2>", 1
        )[1].split("<h2>", 1)[0]
        self.assertNotIn("Conflict Only Manager", zero_stuck_section)


if __name__ == "__main__":
    unittest.main()
