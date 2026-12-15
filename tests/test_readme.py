import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.cli_runner import REPO_ROOT


class ReadmeQuickstartTests(unittest.TestCase):
    def test_readme_quickstart_walkthrough_produces_expected_output(self):
        readme_path = REPO_ROOT / "README.md"
        self.assertTrue(readme_path.is_file(), "README.md should exist")
        readme = readme_path.read_text(encoding="utf-8")

        quickstart_match = re.search(
            r"^## Quick ?start\s*$.*?^```(?:bash|sh)?\s*\n(.*?)^```\s*$",
            readme,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(quickstart_match, "README should have a Quickstart block")
        commands = [
            line.strip()
            for line in quickstart_match.group(1).splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(len(commands), 1, "Quickstart should be one command")
        command = shlex.split(commands[0])
        self.assertEqual(command[:3], ["python", "-m", "stuck_report"])
        self.assertIn("docs/practical-exercise-sample-export.csv", command)
        self.assertIn("--as-of", command)
        as_of = command[command.index("--as-of") + 1]

        with tempfile.TemporaryDirectory() as tmp:
            clean_checkout = Path(tmp)
            shutil.copytree(REPO_ROOT / "stuck_report", clean_checkout / "stuck_report")
            shutil.copy2(REPO_ROOT / "config.json", clean_checkout / "config.json")
            (clean_checkout / "docs").mkdir()
            shutil.copy2(
                REPO_ROOT / "docs" / "practical-exercise-sample-export.csv",
                clean_checkout / "docs" / "practical-exercise-sample-export.csv",
            )

            result = subprocess.run(
                [sys.executable, *command[1:]],
                cwd=clean_checkout,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn(
                "Processed 47 rows: 20 Stuck Applications across 2 Hiring Managers.",
                result.stdout,
            )
            self.assertIn(
                "Wrote 2 Hiring Manager page(s) and index:",
                result.stdout,
            )
            self.assertIn("index.html", result.stdout)

            date_dir = clean_checkout / "output" / as_of
            index_path = date_dir / "index.html"
            dana_path = date_dir / "dana-wu.html"
            mike_path = date_dir / "mike-torres.html"
            self.assertTrue(index_path.is_file())
            self.assertTrue(dana_path.is_file())
            self.assertTrue(mike_path.is_file())
            self.assertEqual(
                sorted(path.name for path in date_dir.iterdir()),
                ["dana-wu.html", "index.html", "mike-torres.html"],
            )

            index_html = index_path.read_text(encoding="utf-8")
            self.assertIn("Office Manager Index", index_html)
            self.assertIn("Run Summary", index_html)
            self.assertIn('href="dana-wu.html"', index_html)
            self.assertIn('href="mike-torres.html"', index_html)

            mike_html = mike_path.read_text(encoding="utf-8")
            self.assertIn("Stuck List: Mike Torres", mike_html)
            self.assertIn("Lena Lee", mike_html)
            self.assertIn("Assessment Score", mike_html)
            self.assertIn("Suggested Next Action", mike_html)


if __name__ == "__main__":
    unittest.main()
