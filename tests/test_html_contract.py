import html
import re
import tempfile
import unittest
from pathlib import Path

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

            for page_html in [index_html, pat_html, escaped_manager_html]:
                self.assertTrue(page_html.startswith("<!DOCTYPE html>"))
                self.assertIn('<html lang="en">', page_html)
                self.assertIn('<meta charset="utf-8">', page_html.lower())
                self.assertIn(GENERATOR_META, page_html)
                self.assertIn("style=", page_html)
                lowered = page_html.lower()
                self.assertNotIn("<script", lowered)
                self.assertNotIn("<link", lowered)
                self.assertNotIn("<img", lowered)
                self.assertNotIn(" src=", lowered)
                self.assertNotIn("http://", lowered)
                self.assertNotIn("https://", lowered)
                self.assertNotIn("javascript:", lowered)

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


if __name__ == "__main__":
    unittest.main()
