import datetime as dt
import html
import re
import tempfile
import unittest
from pathlib import Path

from stuck_report.config import load_config
from stuck_report.ingest import parse_export
from stuck_report.policy import evaluate
from stuck_report.render import build_hiring_manager_filenames, render_index
from tests.cli_runner import REPO_ROOT, run_cli


MESSY_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "messy_export.csv"
GENERATOR_META = '<meta name="generator" content="stuck-report">'


class HtmlContractAcceptanceTests(unittest.TestCase):
    def test_rendered_html_contract_and_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            foreign_name = "notes & café.txt"
            (date_dir / foreign_name).write_text("keep me", encoding="utf-8")

            result = run_cli(
                [
                    str(MESSY_FIXTURE),
                    "--config",
                    str(REPO_ROOT / "config.json"),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)

            index_path = date_dir / "index.html"
            pat_path = date_dir / "pat-manager.html"
            escaped_manager_path = date_dir / "r-d-manager-olaf.html"

            self.assertTrue(index_path.is_file())
            self.assertTrue(pat_path.is_file())
            self.assertTrue(escaped_manager_path.is_file())
            self.assertEqual(
                (date_dir / foreign_name).read_text(encoding="utf-8"), "keep me"
            )

            index_html = index_path.read_text(encoding="utf-8")
            pat_html = pat_path.read_text(encoding="utf-8")
            escaped_manager_html = escaped_manager_path.read_text(encoding="utf-8")

            for page_html, is_manager_page in [
                (index_html, False),
                (pat_html, True),
                (escaped_manager_html, True),
            ]:
                self.assertTrue(page_html.startswith("<!DOCTYPE html>"))
                self.assertIn('<html lang="en">', page_html)
                self.assertIn('<meta charset="utf-8">', page_html.lower())
                self.assertIn(GENERATOR_META, page_html)
                self.assertIn("style=", page_html)
                lowered = page_html.lower()
                self.assertNotIn("<link", lowered)
                self.assertNotIn("<img", lowered)
                self.assertNotIn(" src=", lowered)
                self.assertNotIn("http://", lowered)
                self.assertNotIn("https://", lowered)
                self.assertNotIn("javascript:", lowered)
                if is_manager_page:
                    self.assertIn("<script>", lowered)
                    self.assertIn('id="copy-stuck-list"', page_html)
                    self.assertIn("navigator.clipboard", page_html)
                else:
                    self.assertNotIn("<script", lowered)

            self.assertIn("As-of Date: 2026-11-30", index_html)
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

            summary_counts = {
                "Rows read": "35",
                "Exact Duplicates dropped": "2",
                "Conflicts": "2",
                "Stuck Applications": "20",
                "Hiring Manager pages generated": "2",
                "Zero-stuck Hiring Managers": "1",
                "Data Notes": "4",
                "Missing Hiring Manager Exceptions": "2",
                "Missing Status Date Exceptions": "2",
                "Invalid or Ambiguous Status Date Exceptions": "4",
                "Unknown Status Exceptions": "2",
                "Malformed Row Exceptions": "2",
            }
            for label, count in summary_counts.items():
                self.assertRegex(
                    index_html,
                    rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                )

            self.assertRegex(
                index_html,
                r">Ignored extra columns</th><td[^>]*>Preferred Contact</td>",
            )
            self.assertRegex(
                index_html,
                r">Foreign files</th><td[^>]*>notes &amp; café\.txt</td>",
            )

            self.assertIn(
                "<h2>No stuck candidates this week</h2>\n<ul><li>Quinn Manager</li></ul>",
                index_html,
            )

            hrefs = re.findall(r'<a href="([^"]*)">', index_html)
            self.assertEqual(
                sorted(hrefs),
                sorted(["pat-manager.html", "r-d-manager-olaf.html"]),
            )
            for href in hrefs:
                self.assertNotIn("://", href)
                self.assertNotIn("/", href)
                self.assertTrue((date_dir / href).is_file())

            self.assertIn("Éxc &lt;eption&gt; &amp; &quot;Quoted&quot;", index_html)
            self.assertIn(
                "Mystery &lt;Status&gt; &amp; &quot;?&quot;", index_html
            )
            self.assertIn(
                "HVAC &lt;Tech&gt; &amp; Co", index_html
            )
            self.assertIn(
                "Léa &lt;NoManager&gt; &amp; &quot;Quoted&quot;", index_html
            )
            self.assertIn(
                "Plumber &amp; &lt;Pipe&gt;", index_html
            )
            self.assertIn(
                "Nöte &lt;Score&gt; &amp; &quot;Mismatch&quot;", index_html
            )
            self.assertIn(
                "Cónflict &lt;Person&gt; &amp; &quot;Q&quot;", index_html
            )
            self.assertIn(
                "Cónflict &lt;Manager&gt; &amp; Co", index_html
            )
            self.assertIn("Breaking &lt;Row&gt; &amp; &quot;Quoted&quot;", index_html)

            self.assertIn(
                "Stuck List: R&amp;D &lt;Manager&gt; &quot;Ölaf&quot;",
                escaped_manager_html,
            )
            self.assertIn(
                "Stuck List - R&amp;D &lt;Manager&gt; &quot;Ölaf&quot;",
                escaped_manager_html,
            )
            self.assertIn("As-of Date: 2026-11-30", escaped_manager_html)
            self.assertIn(
                "Zoë &lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; Co",
                escaped_manager_html,
            )
            self.assertIn(
                "Plumber &amp; &lt;Main&gt;", escaped_manager_html
            )
            self.assertIn(
                "Score &lt;80&gt; &amp; &quot;ç&quot;", escaped_manager_html
            )

            self.assertNotIn("<script>alert", escaped_manager_html)
            self.assertNotIn("<Manager>", escaped_manager_html)
            self.assertNotIn("<eption>", index_html)
            self.assertNotIn("<Person>", index_html)
            self.assertNotIn("R&D", index_html.replace("R&amp;D", ""))

            for raw_unsafe in [
                "<eption>",
                "<NoManager>",
                "<Person>",
                "<Status>",
                "<Score>",
                "<Row>",
                "<Pipe>",
            ]:
                self.assertNotIn(raw_unsafe, index_html)

            pat_rows = re.findall(r"<tr>.*?</tr>", pat_html, re.S)
            missing_score_row = next(
                row for row in pat_rows if "Missing Score" in row
            )
            missing_score_cells = re.findall(
                r"<td[^>]*>(.*?)</td>", missing_score_row, re.S
            )
            self.assertEqual(missing_score_cells[-1], "")

            no_date_row = next(
                row for row in pat_rows if "Immediate No Date" in row
            )
            no_date_cells = [
                html.unescape(cell)
                for cell in re.findall(
                    r"<td[^>]*>(.*?)</td>", no_date_row, re.S
                )
            ]
            self.assertEqual(no_date_cells[5], "unknown")

    def test_rendering_seam_escapes_values_and_reports_foreign_files(self):
        as_of = dt.date(2026, 11, 30)
        parsed = parse_export(
            MESSY_FIXTURE.read_text(encoding="utf-8-sig"), as_of=as_of
        )
        config = load_config(REPO_ROOT / "config.json")
        outcome = evaluate(parsed, config, as_of)
        filenames = build_hiring_manager_filenames(outcome.hiring_manager_lists)

        index_html = render_index(
            outcome,
            filenames,
            foreign_files=['<foreign> & "x".txt'],
        )

        self.assertIn(GENERATOR_META, index_html)
        self.assertIn("&lt;foreign&gt; &amp; &quot;x&quot;.txt", index_html)
        self.assertNotIn("<foreign>", index_html)
        self.assertIn("Éxc &lt;eption&gt; &amp; &quot;Quoted&quot;", index_html)
        self.assertIn(
            '<a href="r-d-manager-olaf.html">'
            "R&amp;D &lt;Manager&gt; &quot;Ölaf&quot;</a>",
            index_html,
        )

    def test_stale_tool_pages_are_removed_and_marker_text_in_foreign_html_is_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            stale_tool_page = date_dir / "old-manager.html"
            stale_tool_page.write_text(
                "<!DOCTYPE html><html><head>"
                f"{GENERATOR_META}"
                "</head><body>old</body></html>",
                encoding="utf-8",
            )
            foreign_html = date_dir / "keep.html"
            foreign_html.write_text(
                "<!DOCTYPE html><html><head></head><body>"
                "quotes: &lt;meta name=\"generator\" content=\"stuck-report\"&gt;"
                "</body></html>",
                encoding="utf-8",
            )

            result = run_cli(
                [
                    str(MESSY_FIXTURE),
                    "--config",
                    str(REPO_ROOT / "config.json"),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(stale_tool_page.exists())
            self.assertTrue(foreign_html.is_file())
            index_html = (date_dir / "index.html").read_text(encoding="utf-8")
            self.assertRegex(
                index_html,
                r">Foreign files</th><td[^>]*>keep\.html</td>",
            )

            collision_out = Path(tmp) / "collision-out"
            collision_dir = collision_out / "2026-11-30"
            collision_dir.mkdir(parents=True)
            foreign_index = collision_dir / "index.html"
            foreign_index.write_text(
                "<!DOCTYPE html><html><head></head><body>"
                "meta text: <code>&lt;meta name=\"generator\" "
                "content=\"stuck-report\"&gt;</code>"
                "</body></html>",
                encoding="utf-8",
            )
            result = run_cli(
                [
                    str(MESSY_FIXTURE),
                    "--config",
                    str(REPO_ROOT / "config.json"),
                    "--out",
                    str(collision_out),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(
                foreign_index.read_text(encoding="utf-8"),
                "<!DOCTYPE html><html><head></head><body>"
                "meta text: <code>&lt;meta name=\"generator\" "
                "content=\"stuck-report\"&gt;</code>"
                "</body></html>",
            )
            self.assertEqual(
                sorted(path.name for path in collision_dir.iterdir()),
                ["index.html"],
            )


if __name__ == "__main__":
    unittest.main()
