import json
import re
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.cli_runner import REPO_ROOT, run_cli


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

        expected_output_match = re.search(
            r"The command prints a short summary[^\n]*:\s*\n\s*```text\s*\n(.*?)^```\s*$",
            readme,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(
            expected_output_match, "README should quote the quickstart output"
        )
        expected_lines = [
            line.strip()
            for line in expected_output_match.group(1).splitlines()
            if line.strip()
        ]

        config_example_match = re.search(
            r"^```json\s*\n(.*?)^```\s*$",
            readme,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(
            config_example_match, "README should include an editable config example"
        )
        self.assertEqual(
            json.loads(config_example_match.group(1)),
            json.loads((REPO_ROOT / "config.json").read_text(encoding="utf-8")),
            "README config example should match the shipped config.json",
        )

        test_commands_match = re.search(
            r"Useful focused commands:\s*\n\s*```bash\s*\n(.*?)^```\s*$",
            readme,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(
            test_commands_match, "README should document focused test commands"
        )
        self.assertIn("python -m unittest discover -s tests -v", readme)
        documented_test_modules = re.findall(
            r"tests\.[A-Za-z_][A-Za-z0-9_]*",
            test_commands_match.group(1),
        )
        self.assertTrue(documented_test_modules)
        for module in documented_test_modules:
            module_path = REPO_ROOT / (module.replace(".", "/") + ".py")
            self.assertTrue(module_path.is_file(), f"{module} should exist")

        with tempfile.TemporaryDirectory() as tmp:
            clean_checkout = Path(tmp)
            shutil.copytree(REPO_ROOT / "stuck_report", clean_checkout / "stuck_report")
            shutil.copy2(REPO_ROOT / "config.json", clean_checkout / "config.json")
            (clean_checkout / "docs").mkdir()
            shutil.copy2(
                REPO_ROOT / "docs" / "practical-exercise-sample-export.csv",
                clean_checkout / "docs" / "practical-exercise-sample-export.csv",
            )

            result = run_cli(command[3:], cwd=clean_checkout)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            actual_lines = [
                line.strip().replace("\\", "/")
                for line in result.stdout.splitlines()
                if line.strip()
            ]
            self.assertEqual(actual_lines, expected_lines)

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
