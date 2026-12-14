import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = (
    "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score"
)


class ConfigContractCliTests(unittest.TestCase):
    def run_cli(self, args, cwd=REPO_ROOT, extra_env=None):
        env = os.environ.copy()
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [sys.executable, "-m", "stuck_report", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            env=env,
        )

    def write_export(self, tmp_path, rows=None):
        export_path = tmp_path / "export.csv"
        if rows is None:
            rows = [
                "Alice Adams,alice@example.com,Plumber,Pat Manager,Assessment Completed,2026-11-29,80"
            ]
        export_path.write_text(
            "\n".join([HEADER, *rows]) + "\n",
            encoding="utf-8",
        )
        return export_path

    def write_config(self, tmp_path, config):
        config_path = tmp_path / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        return config_path

    def write_raw_config(self, tmp_path, text):
        config_path = tmp_path / "config.json"
        config_path.write_text(text, encoding="utf-8")
        return config_path

    def valid_config(self):
        return {
            "stale_days": 7,
            "as_of_date": "2026-11-30",
            "statuses": {
                "Assessment Completed": {
                    "stuck": "immediate",
                    "action": "Call candidate to schedule interview",
                },
                "Rejected": {"stuck": "never", "action": None},
            },
        }

    def test_old_python_version_guard_exits_with_upgrade_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "out"
            script = (
                "import runpy, sys\n"
                "sys.version_info = (3, 8, 0, 'final', 0)\n"
                "sys.argv = ['stuck_report', 'export.csv']\n"
                "runpy.run_module('stuck_report', run_name='__main__')\n"
            )
            result = subprocess.run(
                [sys.executable, "-c", script],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("Python 3.9", result.stderr)
            self.assertFalse(out_dir.exists())

    def test_config_validation_and_as_of_date_precedence(self):
        invalid_config_cases = [
            ("malformed JSON", "{not valid json", ["not valid JSON"]),
            (
                "missing stale_days",
                json.dumps(
                    {
                        "as_of_date": "2026-11-30",
                        "statuses": {
                            "Rejected": {"stuck": "never", "action": None}
                        },
                    }
                ),
                ["stale_days"],
            ),
            (
                "missing statuses",
                json.dumps({"stale_days": 7, "as_of_date": "2026-11-30"}),
                ["statuses"],
            ),
            (
                "unknown top-level key",
                json.dumps(
                    {
                        **self.valid_config(),
                        "extra_setting": True,
                    }
                ),
                ["extra_setting"],
            ),
            (
                "unknown status-rule key",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {
                                "stuck": "immediate",
                                "action": "Call candidate to schedule interview",
                                "when": "always",
                            }
                        },
                    }
                ),
                ["when"],
            ),
            (
                "stale_days is a string",
                json.dumps({**self.valid_config(), "stale_days": "seven"}),
                ["stale_days", "seven"],
            ),
            (
                "stale_days is a boolean",
                json.dumps({**self.valid_config(), "stale_days": True}),
                ["stale_days", "True"],
            ),
            (
                "negative stale_days",
                json.dumps({**self.valid_config(), "stale_days": -1}),
                ["stale_days", "-1"],
            ),
            (
                "invalid config as_of_date",
                json.dumps({**self.valid_config(), "as_of_date": "2026-02-31"}),
                ["as_of_date", "2026-02-31"],
            ),
            (
                "wrong-type config as_of_date",
                json.dumps({**self.valid_config(), "as_of_date": 20261130}),
                ["as_of_date", "20261130"],
            ),
            (
                "statuses is not an object",
                json.dumps({**self.valid_config(), "statuses": []}),
                ["statuses"],
            ),
            (
                "status rule is not an object",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {"Assessment Completed": "immediate"},
                    }
                ),
                ["Assessment Completed"],
            ),
            (
                "status rule missing stuck",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {
                                "action": "Call candidate to schedule interview"
                            }
                        },
                    }
                ),
                ["Assessment Completed", "stuck"],
            ),
            (
                "unsupported stuck value",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {
                                "stuck": "sometimes",
                                "action": "Call candidate to schedule interview",
                            }
                        },
                    }
                ),
                ["Assessment Completed", "sometimes"],
            ),
            (
                "wrong-type stuck value",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {
                                "stuck": [],
                                "action": "Call candidate to schedule interview",
                            }
                        },
                    }
                ),
                ["Assessment Completed", "stuck"],
            ),
            (
                "missing action for immediate status",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {"stuck": "immediate"}
                        },
                    }
                ),
                ["Assessment Completed", "action"],
            ),
            (
                "blank action for stale status",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "New candidate": {
                                "stuck": "stale",
                                "action": "   ",
                            }
                        },
                    }
                ),
                ["New candidate", "action"],
            ),
            (
                "wrong-type action",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Assessment Completed": {
                                "stuck": "immediate",
                                "action": 42,
                            }
                        },
                    }
                ),
                ["Assessment Completed", "action", "42"],
            ),
            (
                "action on never status",
                json.dumps(
                    {
                        **self.valid_config(),
                        "statuses": {
                            "Rejected": {
                                "stuck": "never",
                                "action": "Do something",
                            }
                        },
                    }
                ),
                ["Rejected", "action", "Do something"],
            ),
            (
                "config root is not an object",
                json.dumps(["stale_days", 7]),
                ["JSON object"],
            ),
        ]

        for label, config_text, expected_fragments in invalid_config_cases:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    export_path = self.write_export(tmp_path)
                    config_path = self.write_raw_config(tmp_path, config_text)
                    out_dir = tmp_path / "out"
                    out_dir.mkdir()
                    sentinel = out_dir / "office-manager-notes.txt"
                    sentinel.write_text("keep me", encoding="utf-8")

                    result = self.run_cli(
                        [
                            str(export_path),
                            "--config",
                            str(config_path),
                            "--out",
                            str(out_dir),
                        ],
                        cwd=REPO_ROOT,
                    )

                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertTrue(result.stderr.strip())
                    for fragment in expected_fragments:
                        self.assertIn(fragment, result.stderr)
                    self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me")
                    self.assertEqual(
                        sorted(p.name for p in out_dir.iterdir()),
                        ["office-manager-notes.txt"],
                    )

        with self.subTest(label="invalid --as-of date"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                export_path = self.write_export(tmp_path)
                config_path = self.write_config(tmp_path, self.valid_config())
                out_dir = tmp_path / "out"
                out_dir.mkdir()
                sentinel = out_dir / "keep.txt"
                sentinel.write_text("keep me", encoding="utf-8")

                result = self.run_cli(
                    [
                        str(export_path),
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                        "--as-of",
                        "2026-13-01",
                    ],
                    cwd=REPO_ROOT,
                )

                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn("--as-of", result.stderr)
                self.assertIn("2026-13-01", result.stderr)
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me")
                self.assertEqual(
                    sorted(p.name for p in out_dir.iterdir()), ["keep.txt"]
                )

        with self.subTest(label="CLI --as-of overrides config as_of_date"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                export_path = self.write_export(tmp_path)
                config_path = self.write_config(tmp_path, self.valid_config())
                out_dir = tmp_path / "out"

                result = self.run_cli(
                    [
                        str(export_path),
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                        "--as-of",
                        "2026-12-01",
                    ],
                    cwd=REPO_ROOT,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse((out_dir / "2026-11-30").exists())
                index_path = out_dir / "2026-12-01" / "index.html"
                self.assertTrue(index_path.is_file())
                self.assertIn("2026-12-01", index_path.read_text(encoding="utf-8"))
                manager_html = (out_dir / "2026-12-01" / "pat-manager.html").read_text(
                    encoding="utf-8"
                )
                row = re.search(r"<tr>.*?Alice Adams.*?</tr>", manager_html, re.S)
                self.assertIsNotNone(row)
                cells = re.findall(r"<td[^>]*>(.*?)</td>", row.group(0), re.S)
                self.assertEqual(cells[5], "2")

        with self.subTest(label="config as_of_date is used when CLI omits --as-of"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                export_path = self.write_export(tmp_path)
                config_path = self.write_config(tmp_path, self.valid_config())
                out_dir = tmp_path / "out"

                result = self.run_cli(
                    [
                        str(export_path),
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                    ],
                    cwd=REPO_ROOT,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((out_dir / "2026-11-30" / "index.html").is_file())
                self.assertEqual(
                    sorted(p.name for p in out_dir.iterdir()), ["2026-11-30"]
                )

        for label, config in [
            ("null config as_of_date", {**self.valid_config(), "as_of_date": None}),
            (
                "missing config as_of_date",
                {key: value for key, value in self.valid_config().items() if key != "as_of_date"},
            ),
        ]:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    export_path = self.write_export(tmp_path)
                    config_path = self.write_config(tmp_path, config)
                    out_dir = tmp_path / "out"
                    before = dt.date.today().isoformat()

                    result = self.run_cli(
                        [
                            str(export_path),
                            "--config",
                            str(config_path),
                            "--out",
                            str(out_dir),
                        ],
                        cwd=REPO_ROOT,
                    )
                    after = dt.date.today().isoformat()

                    self.assertEqual(result.returncode, 0, result.stderr)
                    created_dates = sorted(p.name for p in out_dir.iterdir())
                    self.assertEqual(len(created_dates), 1)
                    self.assertIn(created_dates[0], {before, after})

    def test_shipped_default_config_encodes_locked_stuck_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = self.write_export(
                tmp_path,
                [
                    "New One,new@example.com,Plumber,Pat Manager,New candidate,2026-11-22,",
                    "Send Two,send@example.com,Plumber,Pat Manager,Send Assessment,2026-11-22,",
                    "Assess Three,assess@example.com,Plumber,Pat Manager,Assessment Completed,2026-11-30,80",
                    "Interview Four,interview@example.com,Plumber,Pat Manager,Interview Requested,2026-11-30,",
                    "Scheduled Five,scheduled@example.com,Plumber,Pat Manager,Interview Scheduled,2026-11-22,",
                    "Offer Six,offer@example.com,Plumber,Pat Manager,Offer Sent,2026-11-22,",
                    "Reject Seven,reject@example.com,Plumber,Pat Manager,Rejected,2026-11-01,",
                    "Boundary Eight,boundary@example.com,Plumber,Pat Manager,New candidate,2026-11-23,",
                ],
            )
            out_dir = tmp_path / "out"

            result = self.run_cli(
                [
                    str(export_path),
                    "--out",
                    str(out_dir),
                    "--as-of",
                    "2026-11-30",
                ],
                cwd=REPO_ROOT,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            manager_html = (out_dir / "2026-11-30" / "pat-manager.html").read_text(
                encoding="utf-8"
            )
            for expected in [
                "New One",
                "Send Two",
                "Assess Three",
                "Interview Four",
                "Scheduled Five",
                "Offer Six",
                "Contact candidate and send assessment, or close if no longer active",
                "Remind candidate to complete assessment; close if unresponsive",
                "Call candidate to schedule interview",
                "Follow up on the interview invitation and help them book",
                "Confirm the interview took place and update the status",
                "Follow up on the offer and update the status",
            ]:
                self.assertIn(expected, manager_html)
            self.assertNotIn("Reject Seven", manager_html)
            self.assertNotIn("Boundary Eight", manager_html)

    def test_default_config_and_output_paths_are_cwd_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = self.write_export(tmp_path)
            self.write_config(tmp_path, self.valid_config())
            env = os.environ.copy()
            existing_pythonpath = env.get("PYTHONPATH")
            env["PYTHONPATH"] = (
                str(REPO_ROOT)
                if not existing_pythonpath
                else str(REPO_ROOT) + os.pathsep + existing_pythonpath
            )

            result = subprocess.run(
                [sys.executable, "-m", "stuck_report", str(export_path)],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                env=env,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            index_path = tmp_path / "output" / "2026-11-30" / "index.html"
            self.assertTrue(index_path.is_file())
            self.assertIn("output", result.stdout)
            self.assertIn("2026-11-30", result.stdout)
            self.assertIn("index.html", result.stdout)

    def test_config_and_out_overrides_are_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export_path = self.write_export(tmp_path)
            config_dir = tmp_path / "settings"
            config_dir.mkdir()
            config_path = self.write_config(config_dir, self.valid_config())
            out_dir = tmp_path / "custom-output"

            result = self.run_cli(
                [
                    str(export_path),
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                ],
                cwd=tmp_path,
                extra_env={
                    "PYTHONPATH": str(REPO_ROOT)
                    + (
                        os.pathsep + os.environ["PYTHONPATH"]
                        if os.environ.get("PYTHONPATH")
                        else ""
                    )
                },
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out_dir / "2026-11-30" / "index.html").is_file())
            self.assertFalse((tmp_path / "output").exists())


if __name__ == "__main__":
    unittest.main()
