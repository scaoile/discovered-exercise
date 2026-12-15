import html
import re
import tempfile
import unittest
from pathlib import Path

from tests.cli_runner import REPO_ROOT, run_cli


MESSY_EXPORT = REPO_ROOT / "tests" / "fixtures" / "messy_export.csv"
SAMPLE_EXPORT = REPO_ROOT / "docs" / "practical-exercise-sample-export.csv"
CONFIG = REPO_ROOT / "config.json"
GOLDEN_DIR = REPO_ROOT / "tests" / "fixtures" / "golden"
AS_OF = "2026-11-30"
GENERATOR_META = '<meta name="generator" content="stuck-report">'

MANAGER_COLUMNS = [
    "Candidate",
    "Email",
    "Job Title",
    "Status",
    "Stuck Reason",
    "Days Stuck",
    "Suggested Next Action",
    "Assessment Score",
]

ACTION_CONTACT = "Contact candidate and send assessment, or close if no longer active"
ACTION_REMIND = "Remind candidate to complete assessment; close if unresponsive"
ACTION_CALL = "Call candidate to schedule interview"
ACTION_FOLLOW_UP = "Follow up on the interview invitation and help them book"
ACTION_CONFIRM_INTERVIEW = "Confirm the interview took place and update the status"
ACTION_OFFER = "Follow up on the offer and update the status"

IMMEDIATE_ASSESSMENT = (
    "Immediate follow-up required (status: Assessment Completed)"
)
IMMEDIATE_INTERVIEW = (
    "Immediate follow-up required (status: Interview Requested)"
)


def _stale_reason(days):
    return f"Stale for {days} days in status (threshold: 7 days)"


def _run_export(export_path, out_dir):
    return run_cli(
        [
            str(export_path),
            "--config",
            str(CONFIG),
            "--out",
            str(out_dir),
            "--as-of",
            AS_OF,
        ],
        cwd=REPO_ROOT,
    )


def _section(page_html, heading):
    marker = f"<h2>{heading}</h2>"
    if page_html.count(marker) != 1:
        raise AssertionError(f"expected one section titled {heading!r}")
    return page_html.split(marker, 1)[1].split("<h2>", 1)[0]


def _table_rows(fragment):
    rows = []
    for row_html in re.findall(r"<tr>(.*?)</tr>", fragment, re.S):
        cells = [
            html.unescape(cell)
            for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row_html, re.S)
        ]
        rows.append(cells)
    return rows


def _body_rows(fragment):
    rows = _table_rows(fragment)
    return rows[1:] if rows else []


def _summary_value(index_html, label):
    match = re.search(
        rf">{re.escape(label)}</th><td[^>]*>(.*?)</td>", index_html, re.S
    )
    if match is None:
        raise AssertionError(f"missing Run Summary row {label!r}")
    return html.unescape(match.group(1))


def _list_items(fragment):
    return [
        html.unescape(item)
        for item in re.findall(r"<li>(.*?)</li>", fragment, re.S)
    ]


def _manager_rows(manager_html):
    rows = _table_rows(manager_html)
    if not rows or rows[0] != MANAGER_COLUMNS:
        raise AssertionError(f"unexpected manager table headers: {rows[:1]!r}")
    return rows[1:]


def _assert_summary(test, index_html, expected):
    actual = {
        label: _summary_value(index_html, label) for label in expected
    }
    test.assertEqual(actual, {label: str(value) for label, value in expected.items()})


def _assert_self_contained(test, page_html):
    test.assertIn(GENERATOR_META, page_html)
    lowered = page_html.lower()
    test.assertIn('<meta charset="utf-8">', lowered)
    test.assertNotIn("<script", lowered)
    test.assertNotIn("<link", lowered)
    test.assertNotIn("<img", lowered)
    test.assertNotIn(" src=", lowered)
    test.assertNotIn("http://", lowered)
    test.assertNotIn("https://", lowered)


class MessyExportAuditAcceptanceTests(unittest.TestCase):
    def test_messy_export_covers_every_brief_case_and_matches_expected_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "out"
            date_dir = out_dir / AS_OF
            date_dir.mkdir(parents=True)
            foreign_file = date_dir / "office-notes.txt"
            foreign_file.write_text("keep me", encoding="utf-8")

            result = _run_export(MESSY_EXPORT, out_dir)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertIn(
                "Processed 35 rows: 20 Stuck Applications across 2 Hiring Managers.",
                result.stdout,
            )
            self.assertIn(
                "Wrote 2 Hiring Manager page(s) and index: "
                f"{date_dir / 'index.html'}",
                result.stdout,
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
            self.assertEqual(foreign_file.read_text(encoding="utf-8"), "keep me")

            # The generated pages are the recorded golden output, so every
            # escaped value, ordering, and section stays stable.
            for filename in [
                "index.html",
                "pat-manager.html",
                "r-d-manager-olaf.html",
            ]:
                with self.subTest(golden=filename):
                    self.assertEqual(
                        (date_dir / filename).read_text(encoding="utf-8"),
                        (GOLDEN_DIR / filename).read_text(encoding="utf-8"),
                    )

            index_html = (date_dir / "index.html").read_text(encoding="utf-8")
            pat_html = (date_dir / "pat-manager.html").read_text(encoding="utf-8")
            escaped_manager_html = (
                date_dir / "r-d-manager-olaf.html"
            ).read_text(encoding="utf-8")
            for page_html in [index_html, pat_html, escaped_manager_html]:
                _assert_self_contained(self, page_html)

            self.assertIn("As-of Date: 2026-11-30", index_html)
            self.assertIn(
                '<h2>Stuck Lists</h2>\n<ul>'
                '<li><a href="pat-manager.html">Pat Manager</a></li>'
                '<li><a href="r-d-manager-olaf.html">'
                "R&amp;D &lt;Manager&gt; &quot;Ölaf&quot;</a></li>"
                "</ul>",
                index_html,
            )
            self.assertIn(
                "<h2>No stuck candidates this week</h2>\n"
                "<ul><li>Quinn Manager</li></ul>",
                index_html,
            )

            _assert_summary(
                self,
                index_html,
                {
                    "Rows read": 35,
                    "Exact Duplicates dropped": 2,
                    "Conflicts": 2,
                    "Missing Hiring Manager Exceptions": 2,
                    "Missing Status Date Exceptions": 2,
                    "Invalid or Ambiguous Status Date Exceptions": 4,
                    "Unknown Status Exceptions": 2,
                    "Malformed Row Exceptions": 2,
                    "Stuck Applications": 20,
                    "Hiring Managers with Stuck Applications": 2,
                    "Hiring Manager pages generated": 2,
                    "Zero-stuck Hiring Managers": 1,
                    "Data Notes": 4,
                    "Ignored extra columns": "Preferred Contact",
                    "Foreign files": "office-notes.txt",
                },
            )
            self.assertEqual(index_html.count("Preferred Contact"), 1)
            for extra_value in [
                "EXTRA-CONTACT-ALPHA",
                "EXTRA-CONTACT-BETA",
                "EXTRA-CONTACT-GAMMA",
            ]:
                self.assertNotIn(extra_value, index_html)
                self.assertNotIn(extra_value, pat_html)

            # Reordered headers, all three accepted date formats, missing
            # manager/date fields, both threshold sides, multi-job Candidates,
            # HTML-sensitive values, and deterministic sorting are all visible
            # in the manager tables.
            expected_pat_rows = [
                [
                    "Both Reasons",
                    "both@example.com",
                    "Plumber",
                    "Assessment Completed",
                    f"{IMMEDIATE_ASSESSMENT}; {_stale_reason(10)}",
                    "10",
                    ACTION_CALL,
                    "85",
                ],
                [
                    "Bob Brown",
                    "bob@example.com",
                    "Electrician",
                    "New candidate",
                    _stale_reason(8),
                    "8",
                    ACTION_CONTACT,
                    "",
                ],
                [
                    "Boundary Eight",
                    "boundary8@example.com",
                    "Plumber",
                    "New candidate",
                    _stale_reason(8),
                    "8",
                    ACTION_CONTACT,
                    "",
                ],
                [
                    "Mia Multi",
                    "mia@example.com",
                    "HVAC Technician",
                    "New candidate",
                    _stale_reason(8),
                    "8",
                    ACTION_CONTACT,
                    "",
                ],
                [
                    "Send Score",
                    "sendscore@example.com",
                    "Plumber",
                    "Send Assessment",
                    _stale_reason(8),
                    "8",
                    ACTION_REMIND,
                    "40",
                ],
                [
                    "Alice Adams",
                    "alice@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "1",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "Dana Date",
                    "dana@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "1",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "Evan Example",
                    "evan@example.com",
                    "Plumber",
                    "Interview Requested",
                    IMMEDIATE_INTERVIEW,
                    "1",
                    ACTION_FOLLOW_UP,
                    "70",
                ],
                [
                    "Mia Multi",
                    "mia@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "1",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "adam ant",
                    "adam@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "0",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "Missing Score",
                    "missing@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "0",
                    ACTION_CALL,
                    "",
                ],
                [
                    "Tie Break",
                    "tie@example.com",
                    "Electrician",
                    "Interview Requested",
                    IMMEDIATE_INTERVIEW,
                    "0",
                    ACTION_FOLLOW_UP,
                    "70",
                ],
                [
                    "Tie Break",
                    "tie@example.com",
                    "Plumber",
                    "Interview Requested",
                    IMMEDIATE_INTERVIEW,
                    "0",
                    ACTION_FOLLOW_UP,
                    "70",
                ],
                [
                    "Zara Zed",
                    "zara@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "0",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "Frank Future",
                    "frank@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "unknown",
                    ACTION_CALL,
                    "75",
                ],
                [
                    "Gina Guess",
                    "gina@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "unknown",
                    ACTION_CALL,
                    "65",
                ],
                [
                    "Hank Holiday",
                    "hank@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "unknown",
                    ACTION_CALL,
                    "60",
                ],
                [
                    "Immediate No Date",
                    "immediate-nodate@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "unknown",
                    ACTION_CALL,
                    "80",
                ],
                [
                    "Iris Invalid",
                    "iris@example.com",
                    "Plumber",
                    "Assessment Completed",
                    IMMEDIATE_ASSESSMENT,
                    "unknown",
                    ACTION_CALL,
                    "55",
                ],
            ]
            self.assertEqual(_manager_rows(pat_html), expected_pat_rows)
            self.assertNotIn("Boundary Seven", pat_html)
            self.assertNotIn("Stale No Date", pat_html)
            self.assertNotIn("Nora No Manager", pat_html)
            self.assertNotIn("Unknown Status", pat_html)
            self.assertNotIn("Jordan Conflict", pat_html)
            self.assertNotIn("breaking-row@example.com", pat_html)

            self.assertEqual(
                _manager_rows(escaped_manager_html),
                [
                    [
                        'Zoë <script>alert("x")</script> & Co',
                        "zoe+html@example.com",
                        "Plumber & <Main>",
                        "Assessment Completed",
                        IMMEDIATE_ASSESSMENT,
                        "1",
                        ACTION_CALL,
                        'Score <80> & "ç"',
                    ]
                ],
            )
            self.assertNotIn("<script>alert", escaped_manager_html)

            duplicates = _list_items(_section(index_html, "Dropped Exact Duplicates"))
            self.assertEqual(
                duplicates,
                [
                    "Line 11 duplicates line 2: Alice Adams "
                    "(alice@example.com), Plumber - exact duplicate row dropped",
                    "Line 33 duplicates line 32: Éxc <eption> & \"Quoted\" "
                    "(escape+html@example.com), HVAC <Tech> & Co - "
                    "exact duplicate row dropped",
                ],
            )

            conflicts_section = _section(index_html, "Conflicts")
            self.assertEqual(
                re.findall(r"<h3>Conflict at lines ([^<]+)</h3>", conflicts_section),
                ["12, 13", "36, 37"],
            )
            conflict_rows = [
                row
                for row in _table_rows(conflicts_section)
                if row and row[0].isdigit()
            ]
            self.assertEqual(
                conflict_rows,
                [
                    [
                        "12",
                        "Jordan Conflict",
                        "jordan@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "2026-11-29",
                        "80",
                        "EXTRA-CONTACT-KAPPA",
                    ],
                    [
                        "13",
                        "Jordan Conflict",
                        "jordan@example.com",
                        "Plumber",
                        "Pat Manager",
                        "New candidate",
                        "2026-11-25",
                        "80",
                        "EXTRA-CONTACT-LAMBDA",
                    ],
                    [
                        "36",
                        'Cónflict <Person> & "Q"',
                        "conflict+html@example.com",
                        "Plumber",
                        'Cónflict <Manager> & Co',
                        "Assessment Completed",
                        "2026-11-29",
                        "80",
                        "EXTRA-CONFLICT-ONE",
                    ],
                    [
                        "37",
                        'Cónflict <Person> & "Q"',
                        "conflict+html@example.com",
                        "Plumber",
                        'Cónflict <Manager> & Co',
                        "New candidate",
                        "2026-11-25",
                        "80",
                        "EXTRA-CONFLICT-TWO",
                    ],
                ],
            )

            missing_managers = _body_rows(
                _section(index_html, "Exceptions: Missing Hiring Manager")
            )
            self.assertEqual(
                [
                    (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
                    for row in missing_managers
                ],
                [
                    (
                        "27",
                        "Nora No Manager",
                        "nora@example.com",
                        "Plumber",
                        "",
                        "Assessment Completed",
                        "2026-11-29",
                    ),
                    (
                        "34",
                        'Léa <NoManager> & "Quoted"',
                        "lea+html@example.com",
                        "Plumber & <Pipe>",
                        "",
                        "Assessment Completed",
                        "2026-11-29",
                    ),
                ],
            )
            for row in missing_managers:
                self.assertIn("Hiring Manager is blank", row[7])
                self.assertIn("not inferred from Job Title", row[7])

            missing_dates = _body_rows(
                _section(index_html, "Exceptions: Missing Status Date")
            )
            self.assertEqual(
                [
                    (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
                    for row in missing_dates
                ],
                [
                    (
                        "28",
                        "Immediate No Date",
                        "immediate-nodate@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "",
                    ),
                    (
                        "29",
                        "Stale No Date",
                        "stale-nodate@example.com",
                        "Plumber",
                        "Pat Manager",
                        "New candidate",
                        "",
                    ),
                ],
            )
            self.assertIn("immediate-stuck", missing_dates[0][7])
            self.assertIn("unknown", missing_dates[0][7])
            self.assertIn("stale threshold", missing_dates[1][7])
            self.assertIn("only reported in Exceptions", missing_dates[1][7])

            invalid_dates = _body_rows(
                _section(index_html, "Exceptions: Invalid or Ambiguous Status Date")
            )
            self.assertEqual(
                [
                    (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
                    for row in invalid_dates
                ],
                [
                    (
                        "7",
                        "Frank Future",
                        "frank@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "12/01/2026",
                    ),
                    (
                        "8",
                        "Gina Guess",
                        "gina@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "29/11/2026",
                    ),
                    (
                        "9",
                        "Hank Holiday",
                        "hank@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "2026-02-30",
                    ),
                    (
                        "10",
                        "Iris Invalid",
                        "iris@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "November 29 2026",
                    ),
                ],
            )
            for row, expected_fragment in zip(
                invalid_dates,
                [
                    "future Status Date",
                    "day-first dates are not accepted",
                    "invalid calendar date",
                    "unsupported Status Date format",
                ],
            ):
                self.assertIn(expected_fragment, row[7])

            unknown_statuses = _body_rows(
                _section(index_html, "Exceptions: Unknown Status")
            )
            self.assertEqual(
                [
                    (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
                    for row in unknown_statuses
                ],
                [
                    (
                        "30",
                        "Unknown Status",
                        "unknown@example.com",
                        "Plumber",
                        "Quinn Manager",
                        "Enigma Status",
                        "2026-11-29",
                    ),
                    (
                        "32",
                        'Éxc <eption> & "Quoted"',
                        "escape+html@example.com",
                        "HVAC <Tech> & Co",
                        "Quinn Manager",
                        'Mystery <Status> & "?"',
                        "2026-11-29",
                    ),
                ],
            )
            for row in unknown_statuses:
                self.assertIn("Unknown Status", row[7])
                self.assertIn("not guessed into a stuck category", row[7])

            malformed = _list_items(_section(index_html, "Exceptions: Malformed Row"))
            self.assertEqual(len(malformed), 2)
            self.assertIn("Line 26: expected 8 fields, found 6", malformed[0])
            self.assertIn("Breaking Row", malformed[0])
            self.assertIn("broken-row@example.com", malformed[0])
            self.assertIn("Line 38: expected 8 fields, found 7", malformed[1])
            self.assertIn('Breaking <Row> & "Quoted"', malformed[1])
            self.assertIn("broken-html@example.com", malformed[1])

            data_notes = _body_rows(_section(index_html, "Data Notes"))
            self.assertEqual(
                [
                    (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
                    for row in data_notes
                ],
                [
                    (
                        "19",
                        "Missing Score",
                        "missing@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Assessment Completed",
                        "",
                    ),
                    (
                        "20",
                        "New Score",
                        "newscore@example.com",
                        "Electrician",
                        "Quinn Manager",
                        "New candidate",
                        "55",
                    ),
                    (
                        "21",
                        "Send Score",
                        "sendscore@example.com",
                        "Plumber",
                        "Pat Manager",
                        "Send Assessment",
                        "40",
                    ),
                    (
                        "35",
                        'Nöte <Score> & "Mismatch"',
                        "note+html@example.com",
                        "Plumber",
                        "Quinn Manager",
                        "New candidate",
                        '<55> & "A"',
                    ),
                ],
            )
            self.assertIn("blank Assessment Score", data_notes[0][7])
            for row in data_notes[1:]:
                self.assertIn("Status/score mismatch", row[7])
                self.assertIn(row[6], row[7])

            for raw_unsafe in [
                "<eption>",
                "<NoManager>",
                "<Person>",
                "<Status>",
                "<Score>",
                "<Row>",
                "<Pipe>",
                "<script>alert",
            ]:
                self.assertNotIn(raw_unsafe, index_html)
            self.assertIn("Éxc &lt;eption&gt; &amp; &quot;Quoted&quot;", index_html)
            self.assertIn(
                "Mystery &lt;Status&gt; &amp; &quot;?&quot;", index_html
            )
            self.assertIn("HVAC &lt;Tech&gt; &amp; Co", index_html)
            self.assertIn("Plumber &amp; &lt;Pipe&gt;", index_html)
            self.assertIn(
                'Cónflict &lt;Person&gt; &amp; &quot;Q&quot;', index_html
            )
            self.assertIn(
                "Cónflict &lt;Manager&gt; &amp; Co", index_html
            )
            self.assertIn("Nöte &lt;Score&gt; &amp; &quot;Mismatch&quot;", index_html)
            self.assertIn("Breaking &lt;Row&gt; &amp; &quot;Quoted&quot;", index_html)

    def test_sample_export_has_expected_end_to_end_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"

            result = _run_export(SAMPLE_EXPORT, out_dir)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            date_dir = out_dir / AS_OF
            self.assertIn(
                "Processed 47 rows: 20 Stuck Applications across 2 Hiring Managers.",
                result.stdout,
            )
            self.assertIn(
                "Wrote 2 Hiring Manager page(s) and index: "
                f"{date_dir / 'index.html'}",
                result.stdout,
            )
            self.assertEqual(
                sorted(path.name for path in date_dir.iterdir()),
                ["dana-wu.html", "index.html", "mike-torres.html"],
            )

            index_html = (date_dir / "index.html").read_text(encoding="utf-8")
            dana_html = (date_dir / "dana-wu.html").read_text(encoding="utf-8")
            mike_html = (date_dir / "mike-torres.html").read_text(encoding="utf-8")
            for page_html in [index_html, dana_html, mike_html]:
                _assert_self_contained(self, page_html)

            self.assertIn("As-of Date: 2026-11-30", index_html)
            self.assertIn(
                '<h2>Stuck Lists</h2>\n<ul>'
                '<li><a href="dana-wu.html">Dana Wu</a></li>'
                '<li><a href="mike-torres.html">Mike Torres</a></li>'
                "</ul>",
                index_html,
            )
            self.assertIn(
                "<h2>No stuck candidates this week</h2>\n<p>None</p>",
                index_html,
            )
            _assert_summary(
                self,
                index_html,
                {
                    "Rows read": 47,
                    "Exact Duplicates dropped": 1,
                    "Conflicts": 2,
                    "Missing Hiring Manager Exceptions": 10,
                    "Missing Status Date Exceptions": 5,
                    "Invalid or Ambiguous Status Date Exceptions": 0,
                    "Unknown Status Exceptions": 0,
                    "Malformed Row Exceptions": 0,
                    "Stuck Applications": 20,
                    "Hiring Managers with Stuck Applications": 2,
                    "Hiring Manager pages generated": 2,
                    "Zero-stuck Hiring Managers": 0,
                    "Data Notes": 10,
                    "Ignored extra columns": "None",
                    "Foreign files": "None",
                },
            )

            self.assertEqual(
                _list_items(_section(index_html, "Dropped Exact Duplicates")),
                [
                    "Line 47 duplicates line 5: Hana Lee "
                    "(hana.lee@example.com), HVAC Technician - "
                    "exact duplicate row dropped"
                ],
            )

            conflicts_section = _section(index_html, "Conflicts")
            self.assertEqual(
                re.findall(r"<h3>Conflict at lines ([^<]+)</h3>", conflicts_section),
                ["6, 48", "24, 25"],
            )
            conflict_rows = [
                row
                for row in _table_rows(conflicts_section)
                if row and row[0].isdigit()
            ]
            self.assertEqual(
                [
                    (row[0], row[1], row[3], row[4], row[5], row[6], row[7])
                    for row in conflict_rows
                ],
                [
                    (
                        "6",
                        "Rosa Lopez",
                        "Plumber",
                        "Mike Torres",
                        "Interview Scheduled",
                        "2026-11-17",
                        "85",
                    ),
                    (
                        "48",
                        "Rosa Lopez",
                        "Plumber",
                        "Mike Torres",
                        "New candidate",
                        "2026-11-28",
                        "",
                    ),
                    (
                        "24",
                        "Tara Reyes",
                        "HVAC Technician",
                        "Mike Torres",
                        "New candidate",
                        "30 Nov 2026",
                        "85",
                    ),
                    (
                        "25",
                        "Tara Reyes",
                        "HVAC Technician",
                        "Mike Torres",
                        "Offer Sent",
                        "24 Nov 2026",
                        "85",
                    ),
                ],
            )

            missing_managers = _body_rows(
                _section(index_html, "Exceptions: Missing Hiring Manager")
            )
            self.assertEqual(
                [(row[0], row[1], row[4], row[5], row[6]) for row in missing_managers],
                [
                    ("8", "Rosa Smith", "", "Offer Sent", "29 Nov 2026"),
                    ("10", "Hana Smith", "", "Assessment Completed", "21 Nov 2026"),
                    ("18", "Eli Garcia", "", "Assessment Completed", "22 Nov 2026"),
                    ("21", "Lena Lee", "", "Interview Scheduled", "2026-11-20"),
                    ("22", "Ben Kim", "", "New candidate", "11/18/2026"),
                    ("28", "Pia Lopez", "", "Interview Scheduled", "2026-11-30"),
                    ("32", "Hana Nguyen", "", "New candidate", "11/15/2026"),
                    ("35", "Pia Lee", "", "Assessment Completed", "11/30/2026"),
                    ("40", "Ana Smith", "", "Send Assessment", "11/26/2026"),
                    ("45", "Eli Kim", "", "Offer Sent", ""),
                ],
            )
            for row in missing_managers:
                self.assertIn("Hiring Manager is blank", row[7])
                self.assertIn("not inferred from Job Title", row[7])

            missing_dates = _body_rows(
                _section(index_html, "Exceptions: Missing Status Date")
            )
            self.assertEqual(
                [(row[0], row[1], row[3], row[4], row[5], row[6]) for row in missing_dates],
                [
                    ("3", "Lena Lee", "HVAC Technician", "Mike Torres", "Interview Requested", ""),
                    ("4", "Carla Nguyen", "HVAC Technician", "Mike Torres", "Interview Scheduled", ""),
                    ("20", "Pia Lee", "Customer Service Rep", "Dana Wu", "Interview Requested", ""),
                    ("45", "Eli Kim", "Electrician", "", "Offer Sent", ""),
                    ("46", "Quinn Santos", "Office Assistant", "Dana Wu", "Send Assessment", ""),
                ],
            )
            self.assertIn("immediate-stuck", missing_dates[0][7])
            self.assertIn("immediate-stuck", missing_dates[2][7])
            for row in [missing_dates[1], missing_dates[3], missing_dates[4]]:
                self.assertIn("only reported in Exceptions", row[7])

            self.assertEqual(
                _section(index_html, "Exceptions: Invalid or Ambiguous Status Date").strip(),
                "<p>None</p>",
            )
            self.assertEqual(
                _section(index_html, "Exceptions: Unknown Status").strip(),
                "<p>None</p>",
            )
            self.assertEqual(
                _section(index_html, "Exceptions: Malformed Row").strip(),
                "<p>None</p>",
            )

            data_notes = _body_rows(_section(index_html, "Data Notes"))
            self.assertEqual(
                [(row[0], row[1], row[3], row[4], row[5], row[6]) for row in data_notes],
                [
                    ("7", "Rosa Lopez", "HVAC Technician", "Mike Torres", "Assessment Completed", ""),
                    ("9", "Nia Brown", "Office Assistant", "Dana Wu", "Send Assessment", "72"),
                    ("16", "Tara Smith", "Office Assistant", "Dana Wu", "Send Assessment", "72"),
                    ("22", "Ben Kim", "Electrician", "", "New candidate", "64"),
                    ("23", "Marco Reyes", "Customer Service Rep", "Dana Wu", "New candidate", "85"),
                    ("32", "Hana Nguyen", "Electrician", "", "New candidate", "85"),
                    ("35", "Pia Lee", "Electrician", "", "Assessment Completed", ""),
                    ("40", "Ana Smith", "Electrician", "", "Send Assessment", "72"),
                    ("44", "Ana Kim", "Customer Service Rep", "Dana Wu", "Send Assessment", "72"),
                    ("46", "Quinn Santos", "Office Assistant", "Dana Wu", "Send Assessment", "85"),
                ],
            )
            self.assertIn("blank Assessment Score", data_notes[0][7])
            self.assertIn("blank Assessment Score", data_notes[6][7])
            for row in [r for r in data_notes if "blank Assessment Score" not in r[7]]:
                self.assertIn(row[6], row[7])

            self.assertEqual(
                _manager_rows(dana_html),
                [
                    [
                        "Kai Lopez",
                        "kai.lopez@example.com",
                        "Office Assistant",
                        "Interview Scheduled",
                        _stale_reason(20),
                        "20",
                        ACTION_CONFIRM_INTERVIEW,
                        "",
                    ],
                    [
                        "Ana Kim",
                        "ana.kim@example.com",
                        "Customer Service Rep",
                        "Send Assessment",
                        _stale_reason(19),
                        "19",
                        ACTION_REMIND,
                        "72",
                    ],
                    [
                        "Pia Patel",
                        "pia.patel@example.com",
                        "Customer Service Rep",
                        "Offer Sent",
                        _stale_reason(19),
                        "19",
                        ACTION_OFFER,
                        "85",
                    ],
                    [
                        "Nia Brown",
                        "nia.brown@example.com",
                        "Office Assistant",
                        "Send Assessment",
                        _stale_reason(18),
                        "18",
                        ACTION_REMIND,
                        "72",
                    ],
                    [
                        "Sam Santos",
                        "sam.santos@example.com",
                        "Office Assistant",
                        "Interview Scheduled",
                        _stale_reason(16),
                        "16",
                        ACTION_CONFIRM_INTERVIEW,
                        "91",
                    ],
                    [
                        "Dev Garcia",
                        "dev.garcia@example.com",
                        "Customer Service Rep",
                        "Offer Sent",
                        _stale_reason(15),
                        "15",
                        ACTION_OFFER,
                        "85",
                    ],
                    [
                        "Carla Garcia",
                        "carla.garcia@example.com",
                        "Office Assistant",
                        "Offer Sent",
                        _stale_reason(12),
                        "12",
                        ACTION_OFFER,
                        "72",
                    ],
                    [
                        "Omar Patel",
                        "omar.patel@example.com",
                        "Office Assistant",
                        "Assessment Completed",
                        f"{IMMEDIATE_ASSESSMENT}; {_stale_reason(11)}",
                        "11",
                        ACTION_CALL,
                        "72",
                    ],
                    [
                        "Tara Lee",
                        "tara.lee@example.com",
                        "Office Assistant",
                        "Send Assessment",
                        _stale_reason(11),
                        "11",
                        ACTION_REMIND,
                        "",
                    ],
                    [
                        "Ana Patel",
                        "ana.patel@example.com",
                        "Customer Service Rep",
                        "Interview Scheduled",
                        _stale_reason(9),
                        "9",
                        ACTION_CONFIRM_INTERVIEW,
                        "85",
                    ],
                    [
                        "Ivan Santos",
                        "ivan.santos@example.com",
                        "Office Assistant",
                        "Assessment Completed",
                        IMMEDIATE_ASSESSMENT,
                        "4",
                        ACTION_CALL,
                        "64",
                    ],
                    [
                        "Lena Smith",
                        "lena.smith@example.com",
                        "Customer Service Rep",
                        "Assessment Completed",
                        IMMEDIATE_ASSESSMENT,
                        "3",
                        ACTION_CALL,
                        "72",
                    ],
                    [
                        "Carla Patel",
                        "carla.patel@example.com",
                        "Office Assistant",
                        "Assessment Completed",
                        IMMEDIATE_ASSESSMENT,
                        "2",
                        ACTION_CALL,
                        "91",
                    ],
                    [
                        "Pia Lee",
                        "pia.lee@example.com",
                        "Customer Service Rep",
                        "Interview Requested",
                        IMMEDIATE_INTERVIEW,
                        "unknown",
                        ACTION_FOLLOW_UP,
                        "91",
                    ],
                ],
            )

            self.assertEqual(
                _manager_rows(mike_html),
                [
                    [
                        "Kai Brown",
                        "kai.brown@example.com",
                        "Plumber",
                        "Interview Requested",
                        f"{IMMEDIATE_INTERVIEW}; {_stale_reason(19)}",
                        "19",
                        ACTION_FOLLOW_UP,
                        "",
                    ],
                    [
                        "Hana Lee",
                        "hana.lee@example.com",
                        "HVAC Technician",
                        "Send Assessment",
                        _stale_reason(18),
                        "18",
                        ACTION_REMIND,
                        "",
                    ],
                    [
                        "Rosa Lopez",
                        "rosa.lopez@example.com",
                        "HVAC Technician",
                        "Assessment Completed",
                        f"{IMMEDIATE_ASSESSMENT}; {_stale_reason(18)}",
                        "18",
                        ACTION_CALL,
                        "",
                    ],
                    [
                        "Lena Lee",
                        "lena.lee@example.com",
                        "Plumber",
                        "Interview Requested",
                        f"{IMMEDIATE_INTERVIEW}; {_stale_reason(15)}",
                        "15",
                        ACTION_FOLLOW_UP,
                        "64",
                    ],
                    [
                        "Pia Kim",
                        "pia.kim@example.com",
                        "Plumber",
                        "Assessment Completed",
                        IMMEDIATE_ASSESSMENT,
                        "2",
                        ACTION_CALL,
                        "85",
                    ],
                    [
                        "Lena Lee",
                        "lena.lee@example.com",
                        "HVAC Technician",
                        "Interview Requested",
                        IMMEDIATE_INTERVIEW,
                        "unknown",
                        ACTION_FOLLOW_UP,
                        "64",
                    ],
                ],
            )

            for manager_page in [dana_html, mike_html]:
                self.assertNotIn("Jade Lee", manager_page)
                self.assertNotIn("Rosa Smith", manager_page)
                self.assertNotIn("Tara Reyes", manager_page)
                self.assertNotIn("Nora No Manager", manager_page)
            self.assertNotIn("Tara Smith", mike_html)
            self.assertNotIn("Quinn Santos", dana_html)


if __name__ == "__main__":
    unittest.main()
