import datetime as dt
import io
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from stuck_report import web
from tests.cli_runner import REPO_ROOT, run_cli
from tests.test_web import (
    build_multipart,
    http_request,
    post_generate,
    snapshot_tree,
)


SAMPLE_RELATIVE_PATH = Path("docs") / "practical-exercise-sample-export.csv"
FORBIDDEN_PAGE_TOKENS = [
    "<script",
    "<link",
    "http://",
    "https://",
    " src=",
    "javascript:",
]


class ReadmeQuickstartTests(unittest.TestCase):
    def _prepare_clean_checkout(self, tmp_path):
        checkout = Path(tmp_path)
        shutil.copytree(REPO_ROOT / "stuck_report", checkout / "stuck_report")
        shutil.copy2(REPO_ROOT / "config.json", checkout / "config.json")
        sample_destination = checkout / SAMPLE_RELATIVE_PATH
        sample_destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / SAMPLE_RELATIVE_PATH, sample_destination)
        return checkout

    def _section(self, readme, heading):
        match = re.search(
            rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)",
            readme,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(match, f"README should have a {heading} section")
        return match.group(1)

    def _commands_in_first_bash_block(self, section):
        match = re.search(
            r"^```(?:bash|sh)?\s*\n(.*?)^```\s*$",
            section,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(match, "section should include a command block")
        return [
            line.strip()
            for line in match.group(1).splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    def _assert_no_scripts_or_external_assets(self, html_text):
        lowered = html_text.lower()
        for token in FORBIDDEN_PAGE_TOKENS:
            self.assertNotIn(token, lowered)

    def _assert_readme_documents_contract(self, readme):
        intro = readme.split("\n## ", 1)[0]
        self.assertIn("Python 3.9", intro)
        self.assertIn("third-party", intro.lower())
        for required in [
            "python -m stuck_report.web",
            "--port",
            "--no-browser",
            "--config",
            "--out",
            "--as-of",
            "stale_days",
            "as_of_date",
            "statuses",
            "immediate",
            "stale",
            "never",
            "action",
            "Interview Scheduled",
            "Gmail",
            "Outlook",
            "Local only",
        ]:
            self.assertIn(required, readme, f"README should document {required}")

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

        self.assertIn("python -m unittest discover -s tests -v", readme)
        documented_test_modules = set(
            re.findall(r"tests\.[A-Za-z_][A-Za-z0-9_]*", readme)
        )
        self.assertTrue(documented_test_modules)
        for module in documented_test_modules:
            module_path = REPO_ROOT / (module.replace(".", "/") + ".py")
            self.assertTrue(module_path.is_file(), f"{module} should exist")

    def _verify_default_launch_opens_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            checkout = self._prepare_clean_checkout(tmp)
            out_dir = checkout / "default-launch-output"
            with mock.patch(
                "stuck_report.web.webbrowser.open",
                side_effect=KeyboardInterrupt,
            ) as open_mock:
                with redirect_stdout(io.StringIO()):
                    returncode = web.main(
                        [
                            "--config",
                            str(checkout / "config.json"),
                            "--out",
                            str(out_dir),
                            "--port",
                            "0",
                        ]
                    )
            self.assertEqual(returncode, 0)
            open_mock.assert_called_once()
            opened_url = open_mock.call_args[0][0]
            self.assertRegex(opened_url, r"^http://127\.0\.0\.1:\d+/$")
            self.assertFalse(out_dir.exists())

    def _verify_web_quickstart(self, web_section):
        web_commands = self._commands_in_first_bash_block(web_section)
        self.assertEqual(len(web_commands), 1, "Web quickstart should be one command")
        web_command = shlex.split(web_commands[0])
        self.assertEqual(web_command[:3], ["python", "-m", "stuck_report.web"])
        self._verify_default_launch_opens_browser()

        with tempfile.TemporaryDirectory() as tmp:
            checkout = self._prepare_clean_checkout(tmp)
            process = subprocess.Popen(
                [sys.executable, *web_command[1:], "--no-browser", "--port", "0"],
                cwd=checkout,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            timer = threading.Timer(20, process.kill)
            timer.start()
            try:
                startup_line = process.stdout.readline()
                self.assertIn(
                    "Stuck Report web app running at http://127.0.0.1:",
                    startup_line,
                )
                port_match = re.search(
                    r"http://127\.0\.0\.1:(\d+)/", startup_line
                )
                self.assertIsNotNone(port_match, startup_line)
                port = int(port_match.group(1))

                date_before = dt.date.today().isoformat()
                status, headers, home_html = http_request(
                    "127.0.0.1", port, "GET", "/"
                )
                date_after = dt.date.today().isoformat()
                self.assertEqual(status, 200)
                self.assertIn("text/html", headers["content-type"])
                self.assertTrue(
                    any(
                        f"Effective As-of Date: {day}" in home_html
                        for day in {date_before, date_after}
                    ),
                    home_html,
                )
                self.assertIn('method="post"', home_html.lower())
                self.assertIn('action="/generate"', home_html)
                self.assertIn('type="file"', home_html.lower())
                self.assertIn('name="export"', home_html)
                self.assertIn('name="as_of"', home_html)
                self.assertIn("Generate", home_html)
                self.assertIn("Local only", home_html)
                self._assert_no_scripts_or_external_assets(home_html)
                self.assertFalse((checkout / "output").exists())

                sample_bytes = (checkout / SAMPLE_RELATIVE_PATH).read_bytes()
                request = build_multipart(
                    file_bytes=sample_bytes,
                    filename="practical-exercise-sample-export.csv",
                    as_of="2026-11-30",
                )
                status, headers, results_html = post_generate(
                    "127.0.0.1", port, request
                )
                self.assertEqual(status, 200, results_html)
                self.assertIn("text/html", headers["content-type"])
                self.assertIn("Stuck Lists Generated", results_html)
                self.assertIn("As-of Date: 2026-11-30", results_html)
                self.assertRegex(results_html, r">Rows read</th><td[^>]*>47</td>")
                self.assertRegex(
                    results_html, r">Stuck Applications</th><td[^>]*>20</td>"
                )
                self.assertRegex(
                    results_html,
                    r">Hiring Manager pages generated</th><td[^>]*>2</td>",
                )
                self.assertIn(
                    'href="/output/2026-11-30/index.html"', results_html
                )
                self.assertIn(
                    'href="/output/2026-11-30/dana-wu.html"', results_html
                )
                self.assertIn(
                    'href="/output/2026-11-30/mike-torres.html"', results_html
                )
                self._assert_no_scripts_or_external_assets(results_html)

                date_dir = checkout / "output" / "2026-11-30"
                self.assertEqual(
                    sorted(path.name for path in date_dir.iterdir()),
                    ["dana-wu.html", "index.html", "mike-torres.html"],
                )
                expected_pages = [
                    (
                        "/output/2026-11-30/index.html",
                        "Office Manager Index",
                    ),
                    (
                        "/output/2026-11-30/dana-wu.html",
                        "Stuck List: Dana Wu",
                    ),
                    (
                        "/output/2026-11-30/mike-torres.html",
                        "Stuck List: Mike Torres",
                    ),
                ]
                for href, expected_text in expected_pages:
                    page_status, _, page_html = http_request(
                        "127.0.0.1", port, "GET", href
                    )
                    self.assertEqual(page_status, 200, href)
                    self.assertIn(expected_text, page_html)
                    self.assertIn(
                        '<meta name="generator" content="stuck-report">',
                        page_html,
                    )
                    filename = href.rsplit("/", 1)[-1]
                    self.assertEqual(
                        page_html,
                        (date_dir / filename).read_text(encoding="utf-8"),
                    )

                config_data = json.loads(
                    (checkout / "config.json").read_text(encoding="utf-8")
                )
                config_data["as_of_date"] = "2026-12-01"
                (checkout / "config.json").write_text(
                    json.dumps(config_data), encoding="utf-8"
                )
                status, _, configured_home = http_request(
                    "127.0.0.1", port, "GET", "/"
                )
                self.assertEqual(status, 200)
                self.assertIn(
                    "Effective As-of Date: 2026-12-01", configured_home
                )

                blank_override_request = build_multipart(
                    file_bytes=sample_bytes,
                    filename="practical-exercise-sample-export.csv",
                    as_of="  ",
                )
                status, _, configured_results = post_generate(
                    "127.0.0.1", port, blank_override_request
                )
                self.assertEqual(status, 200, configured_results)
                self.assertIn("As-of Date: 2026-12-01", configured_results)
                self.assertIn(
                    'href="/output/2026-12-01/index.html"',
                    configured_results,
                )

                status, _, override_results = post_generate(
                    "127.0.0.1", port, request
                )
                self.assertEqual(status, 200, override_results)
                self.assertIn("As-of Date: 2026-11-30", override_results)

                before_invalid = snapshot_tree(checkout / "output")
                invalid_override_request = build_multipart(
                    file_bytes=sample_bytes,
                    filename="practical-exercise-sample-export.csv",
                    as_of="2026-13-01",
                )
                status, _, validation_html = post_generate(
                    "127.0.0.1", port, invalid_override_request
                )
                self.assertEqual(status, 400, validation_html)
                self.assertIn("Nothing was generated", validation_html)
                self.assertIn(
                    "As-of Date override must be an ISO date (YYYY-MM-DD)",
                    validation_html,
                )
                self.assertIn("2026-13-01", validation_html)
                self.assertNotIn("Traceback", validation_html)
                self.assertNotIn('href="/output/', validation_html)
                self.assertEqual(
                    snapshot_tree(checkout / "output"), before_invalid
                )
            finally:
                timer.cancel()
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                stderr = process.stderr.read()
                process.stdout.close()
                process.stderr.close()
            self.assertNotIn("Traceback", stderr)

    def _verify_cli_fallback(self, cli_section):
        cli_commands = self._commands_in_first_bash_block(cli_section)
        self.assertGreaterEqual(len(cli_commands), 1)
        cli_command = shlex.split(cli_commands[0])
        self.assertEqual(cli_command[:3], ["python", "-m", "stuck_report"])
        self.assertIn(str(SAMPLE_RELATIVE_PATH).replace("\\", "/"), cli_command)
        self.assertIn("--as-of", cli_command)
        as_of = cli_command[cli_command.index("--as-of") + 1]

        expected_output_match = re.search(
            r"```text\s*\n(.*?)^```\s*$",
            cli_section,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(
            expected_output_match, "README should quote the CLI fallback output"
        )
        expected_lines = [
            line.strip()
            for line in expected_output_match.group(1).splitlines()
            if line.strip()
        ]

        with tempfile.TemporaryDirectory() as tmp:
            checkout = self._prepare_clean_checkout(tmp)
            result = run_cli(cli_command[3:], cwd=checkout)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            raw_lines = [
                line.strip()
                for line in result.stdout.splitlines()
                if line.strip()
            ]
            self.assertEqual(
                [line.replace("\\", "/") for line in raw_lines],
                expected_lines,
            )
            expected_index_path = str(Path("output") / as_of / "index.html")
            self.assertTrue(
                raw_lines[-1].endswith(expected_index_path),
                raw_lines[-1],
            )

            date_dir = checkout / "output" / as_of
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

    def test_readme_web_quickstart_and_cli_fallback(self):
        readme_path = REPO_ROOT / "README.md"
        self.assertTrue(readme_path.is_file(), "README.md should exist")
        readme = readme_path.read_text(encoding="utf-8")
        self._assert_readme_documents_contract(readme)

        web_section = self._section(readme, "Web quickstart")
        self._verify_web_quickstart(web_section)

        cli_section = self._section(readme, "CLI fallback")
        self._verify_cli_fallback(cli_section)


if __name__ == "__main__":
    unittest.main()
