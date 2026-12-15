import datetime as dt
import html
import re
import tempfile
import unittest
from pathlib import Path

from stuck_report.config import load_config
from stuck_report.ingest import parse_export
from stuck_report.policy import evaluate
from stuck_report.render import (
    build_hiring_manager_filenames,
    render_hiring_manager_page,
    render_index,
)
from tests.cli_runner import REPO_ROOT
from tests.test_web import (
    MESSY_EXPORT,
    SAMPLE_EXPORT,
    build_multipart,
    http_request,
    post_generate,
    running_web_server,
    snapshot_tree,
    write_config,
)


AS_OF = "2026-11-30"
LOCAL_ONLY_CUE = "Local only"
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


def assert_self_contained(test, page_html, allow_copy_script=False):
    lowered = page_html.lower()
    test.assertIn("<!DOCTYPE html>", page_html[:80])
    test.assertIn('lang="en"', lowered)
    test.assertIn('<meta charset="utf-8">', lowered)
    test.assertIn("style=", lowered)
    if allow_copy_script:
        test.assertIn("<script>", lowered)
    else:
        test.assertNotIn("<script", lowered)
    test.assertNotIn("<link", lowered)
    test.assertNotIn("<img", lowered)
    test.assertNotIn(" src=", lowered)
    test.assertNotIn("http://", lowered)
    test.assertNotIn("https://", lowered)
    test.assertNotIn("javascript:", lowered)


def assert_accessible_shell(test, page_html):
    lowered = page_html.lower()
    test.assertIn("<header", lowered)
    test.assertIn("<main", lowered)
    test.assertIn(":focus-visible", lowered)
    test.assertRegex(lowered, r"@media\s*\(\s*max-width:\s*640px\s*\)")
    test.assertIn(LOCAL_ONLY_CUE.lower(), lowered)


def assert_keyboard_table_scroller(test, page_html):
    match = re.search(
        r'<div[^>]*role="region"[^>]*tabindex="0"[^>]*>|<div[^>]*tabindex="0"[^>]*role="region"[^>]*>',
        page_html,
        re.I,
    )
    test.assertIsNotNone(match, "expected a keyboard-focusable table scroller")


class UiUxRedesignAcceptanceTests(unittest.TestCase):
    def test_ui_ux_redesign_preserves_web_contract_and_accessibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date=AS_OF)
            out_dir = tmp_path / "out"

            with running_web_server(config_path, out_dir) as (host, port):
                home_status, _, home_html = http_request(host, port, "GET", "/")
                self.assertEqual(home_status, 200)
                assert_self_contained(self, home_html)
                assert_accessible_shell(self, home_html)
                self.assertIn("<form", home_html)
                self.assertIn("<fieldset", home_html)
                self.assertIn("<legend", home_html)
                self.assertIn('for="export"', home_html)
                self.assertIn('id="export"', home_html)
                self.assertIn('for="as_of"', home_html)
                self.assertIn('id="as_of"', home_html)
                self.assertIn(f"Effective As-of Date: {AS_OF}", home_html)
                home_header = re.search(
                    r"<header\b.*?</header>", home_html, re.S | re.I
                ).group(0)
                self.assertIn(f"Effective As-of Date: {AS_OF}", home_header)
                self.assertIn("Generate", home_html)
                self.assertIn('type="submit"', home_html)
                self.assertIn("min-height: 44px", home_html.lower())

                sample_body, sample_type = build_multipart(
                    file_bytes=SAMPLE_EXPORT.read_bytes(), filename="sample.csv"
                )
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=sample_body,
                    headers={"Content-Type": sample_type},
                )
                self.assertEqual(status, 200, results_html)
                assert_self_contained(self, results_html)
                assert_accessible_shell(self, results_html)
                self.assertIn("Run Summary", results_html)
                self.assertIn(f"As-of Date: {AS_OF}", results_html)
                results_header = re.search(
                    r"<header\b.*?</header>", results_html, re.S | re.I
                ).group(0)
                self.assertIn(f"As-of Date: {AS_OF}", results_header)
                self.assertIn("Open Office Manager Index", results_html)
                self.assertIn(
                    f'href="/output/{AS_OF}/index.html"', results_html
                )
                self.assertIn(
                    f'href="/output/{AS_OF}/dana-wu.html"', results_html
                )
                self.assertIn(
                    f'href="/output/{AS_OF}/mike-torres.html"', results_html
                )
                self.assertIn('href="/"', results_html)
                self.assertRegex(
                    results_html, r">Rows read</th><td[^>]*>47</td>"
                )

                messy_body, messy_type = build_multipart(
                    file_bytes=MESSY_EXPORT.read_bytes(), filename="messy.csv"
                )
                messy_status, _, messy_results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=messy_body,
                    headers={"Content-Type": messy_type},
                )
                self.assertEqual(messy_status, 200, messy_results_html)

                index_status, _, index_html = http_request(
                    host, port, "GET", f"/output/{AS_OF}/index.html"
                )
                self.assertEqual(index_status, 200)
                assert_self_contained(self, index_html)
                assert_accessible_shell(self, index_html)
                for heading in [
                    "Run Summary",
                    "Stuck Lists",
                    "No stuck candidates this week",
                    "Dropped Exact Duplicates",
                    "Conflicts",
                    "Exceptions: Missing Hiring Manager",
                    "Exceptions: Missing Status Date",
                    "Exceptions: Invalid or Ambiguous Status Date",
                    "Exceptions: Unknown Status",
                    "Exceptions: Malformed Row",
                    "Data Notes",
                ]:
                    self.assertIn(f"<h2>{heading}</h2>", index_html)
                self.assertRegex(index_html, r"<h2[^>]*>Exceptions</h2>")
                self.assertLess(
                    index_html.index(">Exceptions</h2>"),
                    index_html.index("<h2>Data Notes</h2>"),
                )
                index_header = re.search(
                    r"<header\b.*?</header>", index_html, re.S | re.I
                ).group(0)
                self.assertIn(f"As-of Date: {AS_OF}", index_header)
                self.assertIn("min-height: 44px", index_html)
                self.assertNotIn("@media print", index_html)
                self.assertIn("<caption", index_html.lower())
                self.assertIn('<th scope="col"', index_html)
                self.assertIn('scope="row"', index_html)
                assert_keyboard_table_scroller(self, index_html)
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

                manager_status, _, manager_html = http_request(
                    host, port, "GET", f"/output/{AS_OF}/pat-manager.html"
                )
                self.assertEqual(manager_status, 200)
                assert_self_contained(self, manager_html, allow_copy_script=True)
                self.assertIn('id="copy-stuck-list"', manager_html)
                self.assertIn("Copy Stuck List", manager_html)
                self.assertIn('role="status"', manager_html)
                self.assertIn('aria-live="polite"', manager_html)
                self.assertIn("navigator.clipboard", manager_html)
                self.assertIn("Stuck List: Pat Manager", manager_html)
                self.assertIn(f"As-of Date: {AS_OF}", manager_html)
                manager_header = re.search(
                    r"<header\b.*?</header>", manager_html, re.S | re.I
                ).group(0)
                self.assertIn(f"As-of Date: {AS_OF}", manager_header)
                self.assertIn("longest stuck first", manager_html.lower())
                self.assertIn("<caption", manager_html.lower())
                self.assertRegex(manager_html, r"<th scope=\"col\"[^>]*>Days Stuck</th>")
                for column in MANAGER_COLUMNS:
                    self.assertRegex(
                        manager_html,
                        rf'<th scope="col"[^>]*>{re.escape(column)}</th>',
                    )
                assert_keyboard_table_scroller(self, manager_html)
                self.assertIn("@media print", manager_html)
                self.assertIn("display: table-header-group", manager_html)
                self.assertIn("break-inside: avoid", manager_html)
                self.assertIn("unknown", manager_html)
                self.assertLess(
                    manager_html.index("Both Reasons"),
                    manager_html.index("Immediate No Date"),
                )
                rows = re.findall(r"<tr>(.*?)</tr>", manager_html, re.S)
                self.assertEqual(len(rows), 20)
                missing_score_row = next(
                    row for row in rows if "Missing Score" in row
                )
                missing_score_cells = re.findall(
                    r"<td[^>]*>(.*?)</td>", missing_score_row, re.S
                )
                self.assertEqual(html.unescape(missing_score_cells[-1]), "")
                action_row = next(row for row in rows if "Bob Brown" in row)
                action_cells = re.findall(
                    r"<td[^>]*>(.*?)</td>", action_row, re.S
                )
                self.assertIn(
                    "Contact candidate and send assessment, or close if no longer active",
                    html.unescape(action_cells[6]),
                )

                before = snapshot_tree(out_dir)
                validation_body, validation_type = build_multipart(
                    file_bytes=b"Candidate Name,Email\nAlice,alice@example.com\n",
                    filename="missing-header.csv",
                )
                validation_status, _, validation_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=validation_body,
                    headers={"Content-Type": validation_type},
                )
                self.assertEqual(validation_status, 400)
                assert_self_contained(self, validation_html)
                assert_accessible_shell(self, validation_html)
                self.assertRegex(
                    validation_html, r'role="alert"'
                )
                self.assertIn('aria-labelledby="validation-error-title"',
                              validation_html)
                self.assertIn(
                    'aria-describedby="as-of-help validation-error"',
                    validation_html,
                )
                self.assertIn(
                    'aria-describedby="export-help validation-error"',
                    validation_html,
                )
                self.assertIn("missing required header", validation_html)
                self.assertNotIn("Traceback", validation_html)
                self.assertNotIn('href="/output/', validation_html)
                self.assertEqual(snapshot_tree(out_dir), before)

    def test_rendering_seam_emits_accessible_print_ready_pages(self):
        as_of = dt.date.fromisoformat(AS_OF)
        parsed = parse_export(
            MESSY_EXPORT.read_text(encoding="utf-8-sig"), as_of=as_of
        )
        config = load_config(REPO_ROOT / "config.json")
        outcome = evaluate(parsed, config, as_of)
        filenames = build_hiring_manager_filenames(outcome.hiring_manager_lists)

        index_html = render_index(outcome, filenames)
        manager_html = render_hiring_manager_page(
            "Pat Manager",
            next(
                item.applications
                for item in outcome.hiring_manager_lists
                if item.hiring_manager == "Pat Manager"
            ),
            as_of,
        )

        assert_self_contained(self, index_html)
        assert_self_contained(self, manager_html, allow_copy_script=True)
        self.assertIn('id="copy-stuck-list"', manager_html)
        self.assertIn("navigator.clipboard", manager_html)
        assert_accessible_shell(self, index_html)
        self.assertIn("@media print", manager_html)
        self.assertIn("<caption", manager_html.lower())
        self.assertIn('scope="col"', manager_html)
        self.assertIn('scope="row"', index_html)
        self.assertIn('role="region"', manager_html)
        self.assertIn('aria-label="', manager_html)
        assert_keyboard_table_scroller(self, manager_html)
        self.assertRegex(index_html, r"<h2[^>]*>Exceptions</h2>")
        self.assertIn("<h2>Data Notes</h2>", index_html)


if __name__ == "__main__":
    unittest.main()
