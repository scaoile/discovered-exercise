import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from tests.cli_runner import REPO_ROOT


class SubmissionPackageTests(unittest.TestCase):
    def _assert_local_markdown_links_resolve(self, path):
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            relative = target.split("#", 1)[0]
            resolved = (path.parent / relative).resolve()
            self.assertTrue(
                resolved.exists(),
                f"{path.name} links to missing path {target}",
            )

    def test_submission_package_contains_required_artifacts_and_links(self):
        required_paths = [
            REPO_ROOT / "SUBMISSION.md",
            REPO_ROOT / "README.md",
            REPO_ROOT / "GLOSSARY.md",
            REPO_ROOT / "config.json",
            REPO_ROOT / "start_app.bat",
            REPO_ROOT / "docs" / "definition-of-done.md",
            REPO_ROOT / "docs" / "submission-writeup.md",
            REPO_ROOT / "docs" / "submission-evidence.md",
            REPO_ROOT / "docs" / "submission-screenshots" / "01-home.png",
            REPO_ROOT / "docs" / "submission-screenshots" / "02-results.png",
            REPO_ROOT / "docs" / "submission-screenshots" / "03-index.png",
            REPO_ROOT / "docs" / "submission-screenshots" / "04-manager.png",
            REPO_ROOT / "submission" / "session-logs" / "README.md",
        ]
        for required in required_paths:
            self.assertTrue(required.exists(), f"missing submission artifact: {required}")

        for markdown in [
            REPO_ROOT / "SUBMISSION.md",
            REPO_ROOT / "docs" / "submission-writeup.md",
            REPO_ROOT / "docs" / "submission-evidence.md",
            REPO_ROOT / "README.md",
        ]:
            self._assert_local_markdown_links_resolve(markdown)

        writeup = (REPO_ROOT / "docs" / "submission-writeup.md").read_text(
            encoding="utf-8"
        )
        for topic in [
            "web app",
            "CLI",
            "127.0.0.1",
            "HTML",
            "Interview Scheduled",
            "plain-text",
            "Reuse across other customers",
            "definition-of-done.md",
        ]:
            self.assertIn(topic, writeup)

        evidence = (REPO_ROOT / "docs" / "submission-evidence.md").read_text(
            encoding="utf-8"
        )
        for topic in [
            "Sample Export",
            "Messy Export",
            "Large Export",
            "CLI fallback",
            "start_app.bat",
        ]:
            self.assertIn(topic, evidence)
        self.assertNotIn("FULL_SUITE_OUTPUT_PLACEHOLDER", evidence)
        for module in set(re.findall(r"tests\.[A-Za-z_][A-Za-z0-9_]*", evidence)):
            self.assertTrue((REPO_ROOT / (module.replace(".", "/") + ".py")).is_file())

        submission = (REPO_ROOT / "SUBMISSION.md").read_text(encoding="utf-8")
        for item in [
            "Setup video link",
            "Operating system used day to day",
            "Machine used to build",
            "AI coding agents used",
            "Tools for running or coordinating several agents",
            "GitHub account",
            "Personal website",
            "X account",
        ]:
            self.assertIn(item, submission)

        log_dir = REPO_ROOT / "submission" / "session-logs"
        logs = sorted(log_dir.glob("*.json"))
        self.assertTrue(logs, "raw session logs should be present")
        excluded_titles = {
            "Practical exercise docs and sample CSV",
            "Pull latest changes",
            "Install frontend-design skill for OpenCode",
        }
        log_text = ""
        for log in logs:
            parsed = json.loads(log.read_text(encoding="utf-8"))
            self.assertIn("info", parsed)
            title = str(parsed.get("info", {}).get("title", ""))
            self.assertNotIn(title, excluded_titles, f"excluded session log present: {log.name}")
            log_text += title
        for web_topic in [
            "Issue #21 frontend implementation",
            "Issue #20 implementation",
            "Issue #19 implementation",
            "Implement issue #18",
        ]:
            self.assertIn(web_topic, log_text)

    @unittest.skipUnless(os.name == "nt", "start_app.bat is a Windows launcher")
    def test_start_app_bat_starts_local_web_app(self):
        bat_path = REPO_ROOT / "start_app.bat"
        bat_text = bat_path.read_text(encoding="utf-8")
        self.assertIn('cd /d "%~dp0"', bat_text)
        self.assertIn("-m stuck_report.web %*", bat_text)

        def kill_tree(process):
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                capture_output=True,
            )

        with tempfile.TemporaryDirectory() as tmp:
            process = subprocess.Popen(
                [
                    "cmd",
                    "/c",
                    "start_app.bat",
                    "--no-browser",
                    "--port",
                    "0",
                    "--out",
                    str(Path(tmp) / "out"),
                ],
                cwd=REPO_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            timer = threading.Timer(20, kill_tree, args=(process,))
            timer.start()
            try:
                startup = process.stdout.readline().strip()
                match = re.search(r"http://127\.0\.0\.1:(\d+)/", startup)
                self.assertIsNotNone(match, startup)
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{match.group(1)}/", timeout=10
                ) as response:
                    page = response.read().decode("utf-8")
                    self.assertEqual(response.status, 200)
                self.assertIn("Effective As-of Date", page)
                self.assertIn('action="/generate"', page)
            finally:
                timer.cancel()
                kill_tree(process)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                stderr = process.stderr.read()
                process.stdout.close()
                process.stderr.close()
            self.assertNotIn("Traceback", stderr)


if __name__ == "__main__":
    unittest.main()
