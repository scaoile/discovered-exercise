import csv
import datetime as dt
import io
import json
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

from stuck_report import web
from tests import test_large_export as large_export_fixture
from tests.cli_runner import REPO_ROOT, run_cli


REPO_CONFIG = REPO_ROOT / "config.json"
SAMPLE_EXPORT = REPO_ROOT / "docs" / "practical-exercise-sample-export.csv"
MESSY_EXPORT = REPO_ROOT / "tests" / "fixtures" / "messy_export.csv"
BOUNDARY = "----stuck-report-test-boundary"


@contextmanager
def running_web_server(config_path, out_dir):
    server = web.create_server(
        config_path=Path(config_path), out_dir=Path(out_dir), port=0
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        yield host, port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def http_request(host, port, method, path, body=None, headers=None):
    connection = HTTPConnection(host, port, timeout=20)
    connection.request(method, path, body=body, headers=headers or {})
    response = connection.getresponse()
    data = response.read().decode("utf-8")
    status = response.status
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    connection.close()
    return status, response_headers, data


def build_multipart(file_bytes=None, filename="export.csv", as_of=None):
    chunks = []
    if file_bytes is not None:
        chunks.append(
            (
                f"--{BOUNDARY}\r\n"
                f'Content-Disposition: form-data; name="export"; filename="{filename}"\r\n'
                "Content-Type: text/csv\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(file_bytes)
        chunks.append(b"\r\n")
    if as_of is not None:
        chunks.append(
            (
                f"--{BOUNDARY}\r\n"
                'Content-Disposition: form-data; name="as_of"\r\n\r\n'
                f"{as_of}\r\n"
            ).encode("utf-8")
        )
    chunks.append(f"--{BOUNDARY}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={BOUNDARY}"


def post_generate(host, port, multipart_request):
    body, content_type = multipart_request
    return http_request(
        host,
        port,
        "POST",
        "/generate",
        body=body,
        headers={"Content-Type": content_type},
    )


def output_hrefs(html_text):
    return sorted(set(re.findall(r'href="(/output/[^"]+)"', html_text)))


def write_config(path, as_of_date="2026-11-30", stale_days=7):
    path.write_text(
        json.dumps(
            {
                "stale_days": stale_days,
                "as_of_date": as_of_date,
                "statuses": {
                    "New candidate": {
                        "stuck": "stale",
                        "action": "Contact candidate and send assessment, or close if no longer active",
                    },
                    "Send Assessment": {
                        "stuck": "stale",
                        "action": "Remind candidate to complete assessment; close if unresponsive",
                    },
                    "Assessment Completed": {
                        "stuck": "immediate",
                        "action": "Call candidate to schedule interview",
                    },
                    "Interview Requested": {
                        "stuck": "immediate",
                        "action": "Follow up on the interview invitation and help them book",
                    },
                    "Interview Scheduled": {
                        "stuck": "stale",
                        "action": "Confirm the interview took place and update the status",
                    },
                    "Offer Sent": {
                        "stuck": "stale",
                        "action": "Follow up on the offer and update the status",
                    },
                    "Rejected": {"stuck": "never", "action": None},
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )


class WebHomeTests(unittest.TestCase):
    def test_home_page_shows_upload_form_effective_as_of_date_and_no_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"

            with running_web_server(config_path, out_dir) as (host, port):
                status, headers, body = http_request(host, port, "GET", "/")

            self.assertEqual(status, 200)
            self.assertIn("text/html", headers["content-type"])
            self.assertIn("utf-8", headers["content-type"].lower())
            self.assertIn("<form", body)
            self.assertIn('method="post"', body.lower())
            self.assertIn('action="/generate"', body)
            self.assertIn('enctype="multipart/form-data"', body.lower())
            self.assertIn('type="file"', body.lower())
            self.assertIn('name="export"', body)
            self.assertIn('name="as_of"', body)
            self.assertIn("Generate", body)
            self.assertIn("2026-11-30", body)
            lowered = body.lower()
            self.assertNotIn("<script", lowered)
            self.assertNotIn("<link", lowered)
            self.assertNotIn("http://", lowered)
            self.assertNotIn("https://", lowered)
            self.assertNotIn(" src=", lowered)
            self.assertNotIn("javascript:", lowered)
            self.assertFalse(out_dir.exists())

    def test_home_page_defaults_effective_as_of_date_to_local_run_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date=None)
            out_dir = tmp_path / "out"

            with running_web_server(config_path, out_dir) as (host, port):
                status, _, body = http_request(host, port, "GET", "/")

            self.assertEqual(status, 200)
            self.assertIn(dt.date.today().isoformat(), body)


def snapshot_tree(root):
    if not root.exists():
        return None
    snapshot = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        snapshot[relative] = path.read_bytes() if path.is_file() else None
    return snapshot


class WebGenerateAcceptanceTests(unittest.TestCase):
    def test_web_upload_generates_results_with_summary_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(), filename="sample.csv"
            )

            with running_web_server(config_path, out_dir) as (host, port):
                status, headers, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )

                self.assertEqual(status, 200, results_html)
                self.assertIn("text/html", headers["content-type"])
                self.assertIn("Run Summary", results_html)
                self.assertIn("2026-11-30", results_html)
                self.assertRegex(results_html, r">Rows read</th><td[^>]*>47</td>")
                self.assertRegex(
                    results_html, r">Stuck Applications</th><td[^>]*>20</td>"
                )
                self.assertRegex(
                    results_html,
                    r">Hiring Manager pages generated</th><td[^>]*>2</td>",
                )
                self.assertIn('href="/output/2026-11-30/index.html"', results_html)
                self.assertIn('href="/output/2026-11-30/dana-wu.html"', results_html)
                self.assertIn('href="/output/2026-11-30/mike-torres.html"', results_html)
                self.assertNotIn("Kai Lopez", results_html)
                self.assertNotIn("kai.lopez@example.com", results_html)
                self.assertNotIn("@@", results_html)
                lowered = results_html.lower()
                self.assertNotIn("<script", lowered)
                self.assertNotIn("<link", lowered)
                self.assertNotIn("http://", lowered)
                self.assertNotIn("https://", lowered)
                self.assertNotIn(" src=", lowered)
                self.assertNotIn("javascript:", lowered)

                date_dir = out_dir / "2026-11-30"
                self.assertEqual(
                    sorted(path.name for path in date_dir.iterdir()),
                    ["dana-wu.html", "index.html", "mike-torres.html"],
                )

                for relative in [
                    "/output/2026-11-30/index.html",
                    "/output/2026-11-30/dana-wu.html",
                    "/output/2026-11-30/mike-torres.html",
                ]:
                    page_status, page_headers, page_html = http_request(
                        host, port, "GET", relative
                    )
                    self.assertEqual(page_status, 200, relative)
                    self.assertIn("text/html", page_headers["content-type"])
                    filename = relative.rsplit("/", 1)[-1]
                    self.assertEqual(
                        page_html,
                        (date_dir / filename).read_text(encoding="utf-8"),
                    )
                    self.assertTrue(page_html.startswith("<!DOCTYPE html>"))
                    self.assertIn(
                        '<meta name="generator" content="stuck-report">', page_html
                    )
                    page_lowered = page_html.lower()
                    if filename == "index.html":
                        self.assertNotIn("<script", page_lowered)
                    else:
                        self.assertIn("<script>", page_lowered)
                        self.assertIn('id="copy-stuck-list"', page_html)
                        self.assertIn("navigator.clipboard", page_html)
                    self.assertNotIn("<link", page_lowered)
                    self.assertNotIn("http://", page_lowered)
                    self.assertNotIn("https://", page_lowered)
                    self.assertNotIn(" src=", page_lowered)

                index_html = (date_dir / "index.html").read_text(encoding="utf-8")
                self.assertIn('href="dana-wu.html"', index_html)
                self.assertIn('href="mike-torres.html"', index_html)
                dana_html = (date_dir / "dana-wu.html").read_text(encoding="utf-8")
                self.assertIn("Kai Lopez", dana_html)
                self.assertIn("As-of Date: 2026-11-30", dana_html)

    def test_as_of_date_override_is_used_and_matches_cli_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            web_out = tmp_path / "web-out"
            cli_out = tmp_path / "cli-out"
            body, content_type = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(),
                filename="sample.csv",
                as_of="2026-12-01",
            )

            with running_web_server(config_path, web_out) as (host, port):
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                self.assertEqual(status, 200, results_html)
                self.assertIn("2026-12-01", results_html)
                self.assertIn('href="/output/2026-12-01/index.html"', results_html)
                self.assertFalse((web_out / "2026-11-30").exists())

                cli_result = run_cli(
                    [
                        str(SAMPLE_EXPORT),
                        "--config",
                        str(config_path),
                        "--out",
                        str(cli_out),
                        "--as-of",
                        "2026-12-01",
                    ],
                    cwd=REPO_ROOT,
                )
                self.assertEqual(cli_result.returncode, 0, cli_result.stderr)

            web_date_dir = web_out / "2026-12-01"
            cli_date_dir = cli_out / "2026-12-01"
            self.assertEqual(
                sorted(path.name for path in web_date_dir.iterdir()),
                sorted(path.name for path in cli_date_dir.iterdir()),
            )
            for path in sorted(cli_date_dir.iterdir()):
                self.assertEqual(
                    (web_date_dir / path.name).read_text(encoding="utf-8"),
                    path.read_text(encoding="utf-8"),
                )

    def test_blank_override_falls_back_to_config_as_of_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(),
                filename="sample.csv",
                as_of="  ",
            )

            with running_web_server(config_path, out_dir) as (host, port):
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )

            self.assertEqual(status, 200, results_html)
            self.assertIn("As-of Date: 2026-11-30", results_html)
            self.assertTrue((out_dir / "2026-11-30" / "index.html").is_file())


class WebExportVariantTests(unittest.TestCase):
    def test_header_only_zero_row_upload_succeeds_with_index_link_and_no_manager_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            header = (
                "Candidate Name,Email,Job Title,Hiring Manager,Status,"
                "Status Date,Assessment Score\n"
            )
            body, content_type = build_multipart(
                file_bytes=header.encode("utf-8"), filename="header-only.csv"
            )

            with running_web_server(config_path, out_dir) as (host, port):
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                self.assertEqual(status, 200, results_html)
                self.assertRegex(results_html, r">Rows read</th><td[^>]*>0</td>")
                self.assertRegex(
                    results_html, r">Stuck Applications</th><td[^>]*>0</td>"
                )
                self.assertRegex(
                    results_html,
                    r">Hiring Manager pages generated</th><td[^>]*>0</td>",
                )
                output_hrefs = sorted(
                    set(re.findall(r'href="(/output/[^"]+)"', results_html))
                )
                self.assertEqual(output_hrefs, ["/output/2026-11-30/index.html"])

                date_dir = out_dir / "2026-11-30"
                self.assertEqual(
                    [path.name for path in date_dir.iterdir()], ["index.html"]
                )
                index_status, _, index_html = http_request(
                    host, port, "GET", "/output/2026-11-30/index.html"
                )
                self.assertEqual(index_status, 200)
                self.assertIn(
                    '<meta name="generator" content="stuck-report">', index_html
                )
                self.assertRegex(index_html, r">Rows read</th><td[^>]*>0</td>")

    def test_messy_export_succeeds_with_exceptions_and_data_notes_reachable_through_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=MESSY_EXPORT.read_bytes(), filename="messy.csv"
            )

            with running_web_server(config_path, out_dir) as (host, port):
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                self.assertEqual(status, 200, results_html)
                expected_counts = {
                    "Rows read": "35",
                    "Exact Duplicates dropped": "2",
                    "Conflicts": "2",
                    "Stuck Applications": "20",
                    "Hiring Manager pages generated": "2",
                    "Zero-stuck Hiring Managers": "1",
                    "Data Notes": "4",
                }
                for label, count in expected_counts.items():
                    self.assertRegex(
                        results_html,
                        rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                    )
                self.assertRegex(
                    results_html,
                    r">Ignored extra columns</th><td[^>]*>Preferred Contact</td>",
                )
                output_hrefs = sorted(
                    set(re.findall(r'href="(/output/[^"]+)"', results_html))
                )
                self.assertEqual(
                    output_hrefs,
                    [
                        "/output/2026-11-30/index.html",
                        "/output/2026-11-30/pat-manager.html",
                        "/output/2026-11-30/r-d-manager-olaf.html",
                    ],
                )
                self.assertNotIn("Alice Adams", results_html)
                self.assertNotIn("@example.com", results_html)

                index_status, _, index_html = http_request(
                    host, port, "GET", "/output/2026-11-30/index.html"
                )
                self.assertEqual(index_status, 200)
                for heading in [
                    "Run Summary",
                    "Exceptions: Missing Hiring Manager",
                    "Exceptions: Missing Status Date",
                    "Exceptions: Invalid or Ambiguous Status Date",
                    "Exceptions: Unknown Status",
                    "Exceptions: Malformed Row",
                    "Data Notes",
                ]:
                    self.assertIn(f"<h2>{heading}</h2>", index_html)
                self.assertIn("Preferred Contact", index_html)
                self.assertIn("Alice Adams", index_html)

                for manager_href in [
                    "/output/2026-11-30/pat-manager.html",
                    "/output/2026-11-30/r-d-manager-olaf.html",
                ]:
                    manager_status, _, manager_html = http_request(
                        host, port, "GET", manager_href
                    )
                    self.assertEqual(manager_status, 200)
                    self.assertIn("Stuck List:", manager_html)

    def test_large_export_upload_through_web_completes_successfully(self):
        header = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,"
            "Status Date,Assessment Score\n"
        )
        buffer = io.StringIO()
        buffer.write(header)
        for index in range(5_000):
            buffer.write(
                f"Stale Candidate {index:05d},stale{index:05d}@example.com,"
                f"Plumber,Alpha Manager,New candidate,2026-11-01,\n"
            )
        for index in range(5_000):
            buffer.write(
                f"Immediate Candidate {index:05d},immediate{index:05d}@example.com,"
                f"Plumber,Beta Manager,Assessment Completed,2026-11-29,80\n"
            )
        export_bytes = buffer.getvalue().encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=export_bytes, filename="large.csv"
            )

            start = time.perf_counter()
            with running_web_server(config_path, out_dir) as (host, port):
                status, _, results_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                elapsed = time.perf_counter() - start
                print(
                    f"\n[web-large-export] 10000 rows uploaded and processed in "
                    f"{elapsed:.2f}s"
                )
                self.assertEqual(status, 200, results_html)
                self.assertRegex(
                    results_html, r">Rows read</th><td[^>]*>10000</td>"
                )
                self.assertRegex(
                    results_html, r">Stuck Applications</th><td[^>]*>10000</td>"
                )
                self.assertRegex(
                    results_html,
                    r">Hiring Manager pages generated</th><td[^>]*>2</td>",
                )
                self.assertIn('href="/output/2026-11-30/index.html"', results_html)
                self.assertIn(
                    'href="/output/2026-11-30/alpha-manager.html"', results_html
                )
                self.assertIn(
                    'href="/output/2026-11-30/beta-manager.html"', results_html
                )
                index_status, _, _ = http_request(
                    host, port, "GET", "/output/2026-11-30/index.html"
                )
                self.assertEqual(index_status, 200)
            self.assertEqual(
                sorted(path.name for path in out_dir.iterdir()), ["2026-11-30"]
            )
            self.assertEqual(
                sorted(
                    path.name for path in (out_dir / "2026-11-30").iterdir()
                ),
                ["alpha-manager.html", "beta-manager.html", "index.html"],
            )


class WebBoundaryHardeningAcceptanceTests(unittest.TestCase):
    def test_web_server_loopback_static_containment_privacy_and_large_upload(self):
        rows = large_export_fixture._build_large_export_rows()
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(large_export_fixture.HEADER)
        writer.writerows(rows)
        export_bytes = buffer.getvalue().encode("utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date=large_export_fixture.AS_OF)
            out_dir = tmp_path / "out"

            with mock.patch(
                "stuck_report.web.webbrowser.open",
                side_effect=KeyboardInterrupt,
            ) as open_mock:
                with redirect_stdout(io.StringIO()):
                    returncode = web.main(
                        [
                            "--config",
                            str(config_path),
                            "--out",
                            str(out_dir),
                            "--port",
                            "0",
                        ]
                    )
            self.assertEqual(returncode, 0)
            open_mock.assert_called_once()
            opened_url = urlsplit(open_mock.call_args[0][0])
            self.assertEqual(opened_url.scheme, "http")
            self.assertEqual(opened_url.hostname, "127.0.0.1")
            self.assertIsNotNone(opened_url.port)
            self.assertGreater(opened_url.port, 0)
            self.assertEqual(opened_url.path, "/")
            self.assertFalse(out_dir.exists())

            network_result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "stuck_report.web",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--host",
                    "0.0.0.0",
                    "--no-browser",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(network_result.returncode, 0)
            self.assertIn("--host", network_result.stderr)
            self.assertNotIn("Traceback", network_result.stderr)
            self.assertFalse(out_dir.exists())

            request_body, content_type = build_multipart(
                file_bytes=export_bytes, filename="large-export.csv"
            )
            captured_stdout = io.StringIO()
            captured_stderr = io.StringIO()
            with running_web_server(config_path, out_dir) as (host, port):
                self.assertEqual(host, "127.0.0.1")
                start = time.perf_counter()
                with redirect_stdout(captured_stdout), redirect_stderr(
                    captured_stderr
                ):
                    status, headers, results_html = http_request(
                        host,
                        port,
                        "POST",
                        "/generate",
                        body=request_body,
                        headers={"Content-Type": content_type},
                    )
                elapsed = time.perf_counter() - start
                print(
                    f"\n[web-large-export] {len(rows)} rows uploaded and "
                    f"processed in {elapsed:.2f}s"
                )
                self.assertEqual(status, 200, results_html)
                self.assertIn("text/html", headers["content-type"])
                logged_output = (
                    captured_stdout.getvalue() + captured_stderr.getvalue()
                )
                self.assertNotIn("Stuck Candidate", logged_output)
                self.assertNotIn("@example.com", logged_output)
                self.assertNotIn("large-export.csv", logged_output)

                expected_counts = {
                    "Rows read": large_export_fixture.EXPECTED_ROWS_READ,
                    "Exact Duplicates dropped": (
                        large_export_fixture.EXPECTED_EXACT_DUPLICATES
                    ),
                    "Conflicts": large_export_fixture.EXPECTED_CONFLICTS,
                    "Missing Hiring Manager Exceptions": (
                        large_export_fixture.EXPECTED_MISSING_HIRING_MANAGERS
                    ),
                    "Missing Status Date Exceptions": (
                        large_export_fixture.EXPECTED_MISSING_STATUS_DATES
                    ),
                    "Invalid or Ambiguous Status Date Exceptions": (
                        large_export_fixture.EXPECTED_INVALID_STATUS_DATES
                    ),
                    "Unknown Status Exceptions": (
                        large_export_fixture.EXPECTED_UNKNOWN_STATUSES
                    ),
                    "Malformed Row Exceptions": 0,
                    "Stuck Applications": (
                        large_export_fixture.EXPECTED_STUCK_APPLICATIONS
                    ),
                    "Hiring Managers with Stuck Applications": (
                        large_export_fixture.EXPECTED_HIRING_MANAGER_PAGES
                    ),
                    "Hiring Manager pages generated": (
                        large_export_fixture.EXPECTED_HIRING_MANAGER_PAGES
                    ),
                    "Zero-stuck Hiring Managers": (
                        large_export_fixture.EXPECTED_ZERO_STUCK_HIRING_MANAGERS
                    ),
                    "Data Notes": large_export_fixture.EXPECTED_DATA_NOTES,
                }
                for label, count in expected_counts.items():
                    self.assertRegex(
                        results_html,
                        rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                    )
                self.assertNotIn("Stuck Candidate", results_html)
                self.assertNotIn("@example.com", results_html)

                output_hrefs = sorted(
                    set(re.findall(r'href="([^"]+)"', results_html))
                )
                expected_filenames = ["index.html"] + [
                    f"manager-{index:02d}.html" for index in range(1, 11)
                ]
                expected_hrefs = sorted(
                    [
                        f"/output/{large_export_fixture.AS_OF}/{filename}"
                        for filename in expected_filenames
                    ]
                    + ["/"]
                )
                self.assertEqual(output_hrefs, expected_hrefs)
                for href in output_hrefs:
                    self.assertNotIn("Stuck Candidate", href)
                    self.assertNotIn("@", href)
                    self.assertNotIn("large-export.csv", href)

                date_dir = out_dir / large_export_fixture.AS_OF
                self.assertEqual(
                    sorted(path.name for path in date_dir.iterdir()),
                    sorted(expected_filenames),
                )

                home_status, _, home_html = http_request(host, port, "GET", "/")
                self.assertEqual(home_status, 200)
                pages_to_check = [("home", home_html), ("results", results_html)]
                for href in sorted(set(output_hrefs)):
                    if not href.startswith("/output/"):
                        continue
                    page_status, _, page_html = http_request(
                        host, port, "GET", href
                    )
                    self.assertEqual(page_status, 200, href)
                    self.assertTrue(
                        page_html.startswith("<!DOCTYPE html>"), href
                    )
                    self.assertIn(
                        '<meta name="generator" content="stuck-report">',
                        page_html,
                        href,
                    )
                    filename = href.rsplit("/", 1)[-1]
                    self.assertEqual(
                        page_html,
                        (date_dir / filename).read_text(encoding="utf-8"),
                        href,
                    )
                    pages_to_check.append((href, page_html))

                index_status, _, index_html = http_request(
                    host,
                    port,
                    "GET",
                    f"/output/{large_export_fixture.AS_OF}/index.html",
                )
                self.assertEqual(index_status, 200)
                for label, count in expected_counts.items():
                    self.assertRegex(
                        index_html,
                        rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                    )

                for page_name, page_html in pages_to_check:
                    lowered = page_html.lower()
                    with self.subTest(page=page_name):
                        if 'id="copy-stuck-list"' in page_html:
                            self.assertIn("<script>", lowered)
                            self.assertIn("navigator.clipboard", page_html)
                        else:
                            self.assertNotIn("<script", lowered)
                        self.assertNotIn("<link", lowered)
                        self.assertNotIn("http://", lowered)
                        self.assertNotIn("https://", lowered)
                        self.assertNotIn(" src=", lowered)
                        self.assertNotIn("javascript:", lowered)

                foreign_html = (
                    "<!DOCTYPE html><html><head></head>"
                    "<body>foreign-content</body></html>"
                )
                (date_dir / "foreign.html").write_text(
                    foreign_html, encoding="utf-8"
                )
                (date_dir / "notes.txt").write_text(
                    "notes-content", encoding="utf-8"
                )
                sub_dir = date_dir / "sub"
                sub_dir.mkdir()
                (sub_dir / "index.html").write_text(
                    "<!DOCTYPE html><html><head>"
                    '<meta name="generator" content="stuck-report">'
                    "</head><body>sub-content</body></html>",
                    encoding="utf-8",
                )
                (tmp_path / "secret.html").write_text(
                    "<!DOCTYPE html><html><head>"
                    '<meta name="generator" content="stuck-report">'
                    "</head><body>secret-content</body></html>",
                    encoding="utf-8",
                )
                output_prefix = f"/output/{large_export_fixture.AS_OF}"
                for blocked_path in [
                    f"{output_prefix}/missing.html",
                    f"{output_prefix}/foreign.html",
                    f"{output_prefix}/notes.txt",
                    f"{output_prefix}/sub/index.html",
                    f"{output_prefix}/",
                    output_prefix,
                    "/output/",
                    "/output",
                    "/output/2026-13-40/index.html",
                    f"{output_prefix}/../secret.html",
                    f"{output_prefix}/%2e%2e/secret.html",
                    f"{output_prefix}/..%2fsecret.html",
                    f"{output_prefix}/..%5csecret.html",
                    "/output/../../secret.html",
                    "/output/%2e%2e/secret.html",
                    "/secret.html",
                    "/etc/passwd",
                ]:
                    with self.subTest(blocked=blocked_path):
                        blocked_status, _, blocked_html = http_request(
                            host, port, "GET", blocked_path
                        )
                        self.assertEqual(
                            blocked_status, 404, blocked_path
                        )
                        self.assertNotIn("secret-content", blocked_html)
                        self.assertNotIn("foreign-content", blocked_html)
                        self.assertNotIn("notes-content", blocked_html)
                        self.assertNotIn("sub-content", blocked_html)
                        self.assertNotIn("Directory listing", blocked_html)
                        self.assertNotIn("Traceback", blocked_html)

            all_uploaded_paths = [
                path.relative_to(tmp_path)
                for path in tmp_path.rglob("*")
                if path.is_file()
            ]
            self.assertFalse(
                any(str(path).endswith(".csv") for path in all_uploaded_paths),
                all_uploaded_paths,
            )
            self.assertFalse(
                any("large-export" in str(path) for path in all_uploaded_paths),
                all_uploaded_paths,
            )
            self.assertEqual(
                sorted(path.name for path in out_dir.iterdir()),
                [large_export_fixture.AS_OF],
            )


class WebValidationTests(unittest.TestCase):
    def test_blocking_validation_failures_return_400_without_traceback_or_output_changes(self):
        header = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,"
            "Status Date,Assessment Score\n"
        )
        alice_row = (
            "Alice Adams,alice@example.com,Plumber,Pat Manager,"
            "Assessment Completed,2026-11-29,80\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            (date_dir / "old-manager.html").write_text(
                "<!DOCTYPE html><html><head>"
                '<meta name="generator" content="stuck-report">'
                "</head><body>old</body></html>",
                encoding="utf-8",
            )
            (date_dir / "notes.txt").write_text("keep me", encoding="utf-8")
            (date_dir / "dana-wu.html").write_text(
                "my own dana file", encoding="utf-8"
            )
            before = snapshot_tree(out_dir)

            cases = [
                (
                    "no multipart parts",
                    build_multipart(file_bytes=None),
                    "multipart",
                ),
                (
                    "empty file selection",
                    build_multipart(file_bytes=b"", filename=""),
                    "choose a CSV Export file",
                ),
                (
                    "malformed multipart body",
                    (
                        b"not a multipart body",
                        f"multipart/form-data; boundary={BOUNDARY}",
                    ),
                    "multipart",
                ),
                (
                    "missing closing boundary",
                    (
                        (
                            f"--{BOUNDARY}\r\n"
                            'Content-Disposition: form-data; name="export"; '
                            'filename="export.csv"\r\n'
                            "Content-Type: text/csv\r\n\r\n"
                            f"{header}{alice_row}"
                        ).encode("utf-8"),
                        f"multipart/form-data; boundary={BOUNDARY}",
                    ),
                    "multipart",
                ),
                (
                    "duplicate as-of override",
                    (
                        (
                            f"--{BOUNDARY}\r\n"
                            'Content-Disposition: form-data; name="export"; '
                            'filename="export.csv"\r\n'
                            "Content-Type: text/csv\r\n\r\n"
                            f"{header}{alice_row}\r\n"
                            f"--{BOUNDARY}\r\n"
                            'Content-Disposition: form-data; name="as_of"\r\n\r\n'
                            "2026-11-30\r\n"
                            f"--{BOUNDARY}\r\n"
                            'Content-Disposition: form-data; name="as_of"\r\n\r\n'
                            "2026-12-01\r\n"
                            f"--{BOUNDARY}--\r\n"
                        ).encode("utf-8"),
                        f"multipart/form-data; boundary={BOUNDARY}",
                    ),
                    "more than one As-of Date override",
                ),
                (
                    "wrong content type",
                    (b"export=abc", "application/x-www-form-urlencoded"),
                    "multipart/form-data",
                ),
                (
                    "zero length body",
                    (b"", f"multipart/form-data; boundary={BOUNDARY}"),
                    "CSV Export",
                ),
                (
                    "empty export",
                    build_multipart(file_bytes=b"", filename="export.csv"),
                    "Export is empty",
                ),
                (
                    "whitespace export",
                    build_multipart(
                        file_bytes=b"   \n\t\n", filename="export.csv"
                    ),
                    "Export is empty",
                ),
                (
                    "invalid override",
                    build_multipart(
                        file_bytes=SAMPLE_EXPORT.read_bytes(),
                        filename="sample.csv",
                        as_of="2026-13-01",
                    ),
                    "As-of Date override",
                ),
                (
                    "missing header",
                    build_multipart(
                        file_bytes=(
                            "Candidate Name,Email\n"
                            "Alice,alice@example.com\n"
                        ).encode("utf-8"),
                        filename="missing-header.csv",
                    ),
                    "missing required header",
                ),
                (
                    "duplicate header",
                    build_multipart(
                        file_bytes=(
                            header.rstrip("\n") + ", Email\n" + alice_row
                        ).encode("utf-8"),
                        filename="duplicate-header.csv",
                    ),
                    "duplicate required header",
                ),
                (
                    "non-utf8 upload",
                    build_multipart(
                        file_bytes=b"\xff\xfe\x00\x01",
                        filename="binary.csv",
                    ),
                    "UTF-8",
                ),
                (
                    "target collision",
                    build_multipart(
                        file_bytes=SAMPLE_EXPORT.read_bytes(),
                        filename="sample.csv",
                    ),
                    "dana-wu.html",
                ),
            ]

            with running_web_server(config_path, out_dir) as (host, port):
                for label, (request_body, content_type), expected_error in cases:
                    with self.subTest(case=label):
                        status, headers, response_html = http_request(
                            host,
                            port,
                            "POST",
                            "/generate",
                            body=request_body,
                            headers={"Content-Type": content_type},
                        )
                        self.assertEqual(status, 400, response_html)
                        self.assertIn("text/html", headers["content-type"])
                        self.assertIn(expected_error, response_html)
                        self.assertNotIn("Traceback", response_html)
                        self.assertEqual(snapshot_tree(out_dir), before)

    def test_invalid_config_shows_plain_error_on_home_and_generate_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_config = tmp_path / "bad-config.json"
            bad_config.write_text("{not json", encoding="utf-8")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(), filename="sample.csv"
            )

            with running_web_server(bad_config, out_dir) as (host, port):
                home_status, _, home_html = http_request(host, port, "GET", "/")
                self.assertEqual(home_status, 200)
                self.assertIn("not valid JSON", home_html)
                self.assertNotIn("Traceback", home_html)

                status, _, response_html = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                self.assertEqual(status, 400)
                self.assertIn("not valid JSON", response_html)
                self.assertNotIn("Traceback", response_html)

            self.assertFalse(out_dir.exists())


class WebValidationAsOfDateAcceptanceTests(unittest.TestCase):
    def test_web_validation_errors_as_of_override_and_messy_zero_row_results(self):
        header = (
            "Candidate Name,Email,Job Title,Hiring Manager,Status,"
            "Status Date,Assessment Score\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            date_dir = out_dir / "2026-11-30"
            date_dir.mkdir(parents=True)
            (date_dir / "old-manager.html").write_text(
                "<!DOCTYPE html><html><head>"
                '<meta name="generator" content="stuck-report">'
                "</head><body>old</body></html>",
                encoding="utf-8",
            )
            (date_dir / "notes.txt").write_text("keep me", encoding="utf-8")
            (date_dir / "dana-wu.html").write_text(
                "my own dana file", encoding="utf-8"
            )
            before = snapshot_tree(out_dir)
            before_date_dir = snapshot_tree(date_dir)

            with running_web_server(config_path, out_dir) as (host, port):
                home_status, _, home_html = http_request(host, port, "GET", "/")
                self.assertEqual(home_status, 200)
                self.assertIn("Effective As-of Date: 2026-11-30", home_html)
                self.assertIn('name="as_of"', home_html)

                validation_cases = [
                    (
                        "invalid override",
                        build_multipart(
                            file_bytes=SAMPLE_EXPORT.read_bytes(),
                            filename="sample.csv",
                            as_of="2026-13-01",
                        ),
                        "As-of Date override",
                    ),
                    (
                        "missing header",
                        build_multipart(
                            file_bytes=(
                                "Candidate Name,Email\n"
                                "Alice,alice@example.com\n"
                            ).encode("utf-8"),
                            filename="missing-header.csv",
                        ),
                        "missing required header",
                    ),
                    (
                        "no-header CSV with data",
                        build_multipart(
                            file_bytes=(
                                "Alice Adams,alice@example.com,Plumber,"
                                "Pat Manager,Assessment Completed,2026-11-29,80\n"
                            ).encode("utf-8"),
                            filename="no-header.csv",
                        ),
                        "missing required header",
                    ),
                    (
                        "duplicate header",
                        build_multipart(
                            file_bytes=(
                                header.rstrip("\n")
                                + ", Email\nAlice,alice@example.com,Plumber,"
                                "Pat Manager,Assessment Completed,2026-11-29,80\n"
                            ).encode("utf-8"),
                            filename="duplicate-header.csv",
                        ),
                        "duplicate required header",
                    ),
                    (
                        "empty export",
                        build_multipart(
                            file_bytes=b"   \n\t\n", filename="empty.csv"
                        ),
                        "Export is empty",
                    ),
                    (
                        "missing upload",
                        build_multipart(
                            file_bytes=None, as_of="2026-11-30"
                        ),
                        "choose a CSV Export file",
                    ),
                    (
                        "malformed multipart",
                        (
                            b"not a multipart body",
                            f"multipart/form-data; boundary={BOUNDARY}",
                        ),
                        "multipart",
                    ),
                    (
                        "foreign target collision",
                        build_multipart(
                            file_bytes=SAMPLE_EXPORT.read_bytes(),
                            filename="sample.csv",
                        ),
                        "dana-wu.html",
                    ),
                ]

                for label, multipart_request, expected_error in validation_cases:
                    with self.subTest(case=label):
                        status, _, response_html = post_generate(
                            host, port, multipart_request
                        )
                        self.assertEqual(status, 400, response_html)
                        self.assertIn(expected_error, response_html)
                        self.assertNotIn("Traceback", response_html)
                        self.assertNotIn('href="/output/', response_html)
                        self.assertEqual(snapshot_tree(out_dir), before)

                zero_status, _, zero_html = post_generate(
                    host,
                    port,
                    build_multipart(
                        file_bytes=header.encode("utf-8"),
                        filename="header-only.csv",
                        as_of="2026-12-01",
                    ),
                )
                self.assertEqual(zero_status, 200, zero_html)
                self.assertIn("As-of Date: 2026-12-01", zero_html)
                self.assertRegex(zero_html, r">Rows read</th><td[^>]*>0</td>")
                self.assertRegex(
                    zero_html, r">Stuck Applications</th><td[^>]*>0</td>"
                )
                self.assertRegex(
                    zero_html,
                    r">Hiring Manager pages generated</th><td[^>]*>0</td>",
                )
                self.assertEqual(
                    output_hrefs(zero_html),
                    ["/output/2026-12-01/index.html"],
                )
                self.assertEqual(
                    [path.name for path in (out_dir / "2026-12-01").iterdir()],
                    ["index.html"],
                )
                self.assertEqual(snapshot_tree(date_dir), before_date_dir)
                zero_index_status, _, zero_index_html = http_request(
                    host, port, "GET", "/output/2026-12-01/index.html"
                )
                self.assertEqual(zero_index_status, 200)
                self.assertRegex(
                    zero_index_html, r">Rows read</th><td[^>]*>0</td>"
                )

                messy_status, _, messy_html = post_generate(
                    host,
                    port,
                    build_multipart(
                        file_bytes=MESSY_EXPORT.read_bytes(),
                        filename="messy.csv",
                    ),
                )
                self.assertEqual(messy_status, 200, messy_html)
                self.assertIn("As-of Date: 2026-11-30", messy_html)
                expected_counts = {
                    "Rows read": "35",
                    "Exact Duplicates dropped": "2",
                    "Conflicts": "2",
                    "Stuck Applications": "20",
                    "Hiring Manager pages generated": "2",
                    "Zero-stuck Hiring Managers": "1",
                    "Data Notes": "4",
                }
                for label, count in expected_counts.items():
                    self.assertRegex(
                        messy_html,
                        rf">{re.escape(label)}</th><td[^>]*>{count}</td>",
                    )
                self.assertIn("Preferred Contact", messy_html)
                self.assertIn("dana-wu.html", messy_html)
                self.assertIn("notes.txt", messy_html)
                self.assertEqual(
                    output_hrefs(messy_html),
                    [
                        "/output/2026-11-30/index.html",
                        "/output/2026-11-30/pat-manager.html",
                        "/output/2026-11-30/r-d-manager-olaf.html",
                    ],
                )
                self.assertNotIn("Alice Adams", messy_html)
                self.assertNotIn("@example.com", messy_html)
                self.assertTrue((date_dir / "notes.txt").is_file())
                self.assertEqual(
                    (date_dir / "dana-wu.html").read_text(encoding="utf-8"),
                    "my own dana file",
                )
                self.assertFalse((date_dir / "old-manager.html").exists())

                index_status, _, index_html = http_request(
                    host, port, "GET", "/output/2026-11-30/index.html"
                )
                self.assertEqual(index_status, 200)
                for heading in [
                    "Run Summary",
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
                self.assertIn("Alice Adams", index_html)
                self.assertIn("Status/score mismatch", index_html)
                self.assertIn("Missing Score", index_html)
                self.assertIn("dana-wu.html", index_html)

                manager_status, _, manager_html = http_request(
                    host, port, "GET", "/output/2026-11-30/pat-manager.html"
                )
                self.assertEqual(manager_status, 200)
                self.assertIn("Stuck List: Pat Manager", manager_html)

                write_config(config_path, as_of_date=None)
                date_before = dt.date.today().isoformat()
                default_status, _, default_html = http_request(
                    host, port, "GET", "/"
                )
                date_after = dt.date.today().isoformat()
                self.assertEqual(default_status, 200)
                self.assertTrue(
                    any(
                        f"Effective As-of Date: {day}" in default_html
                        for day in {date_before, date_after}
                    )
                )
                date_before = dt.date.today().isoformat()
                default_post_status, _, default_post_html = post_generate(
                    host,
                    port,
                    build_multipart(
                        file_bytes=header.encode("utf-8"),
                        filename="header-only.csv",
                    ),
                )
                date_after = dt.date.today().isoformat()
                self.assertEqual(
                    default_post_status, 200, default_post_html
                )
                match = re.search(
                    r"As-of Date: (\d{4}-\d{2}-\d{2})", default_post_html
                )
                self.assertIsNotNone(match, default_post_html)
                effective_day = match.group(1)
                self.assertIn(effective_day, {date_before, date_after})
                self.assertIn(
                    f'href="/output/{effective_day}/index.html"',
                    default_post_html,
                )

            sample_request = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(), filename="sample.csv"
            )
            missing_config = tmp_path / "missing-config.json"
            missing_out = tmp_path / "missing-out"
            with running_web_server(missing_config, missing_out) as (
                host,
                port,
            ):
                missing_status, _, missing_html = post_generate(
                    host, port, sample_request
                )
            self.assertEqual(missing_status, 400, missing_html)
            self.assertIn("could not read config file", missing_html)
            self.assertNotIn("Traceback", missing_html)
            self.assertNotIn('href="/output/', missing_html)
            self.assertFalse(missing_out.exists())

            bad_config = tmp_path / "bad-config.json"
            bad_config.write_text("{not json", encoding="utf-8")
            bad_out = tmp_path / "bad-out"
            with running_web_server(bad_config, bad_out) as (host, port):
                bad_home_status, _, bad_home_html = http_request(
                    host, port, "GET", "/"
                )
                self.assertEqual(bad_home_status, 200)
                self.assertIn("not valid JSON", bad_home_html)
                self.assertNotIn("Traceback", bad_home_html)
                self.assertNotIn('href="/output/', bad_home_html)
                bad_status, _, bad_html = post_generate(
                    host, port, sample_request
                )
            self.assertEqual(bad_status, 400, bad_html)
            self.assertIn("not valid JSON", bad_html)
            self.assertNotIn("Traceback", bad_html)
            self.assertNotIn('href="/output/', bad_html)
            self.assertFalse(bad_out.exists())


class WebOutputServingTests(unittest.TestCase):
    def test_output_route_serves_only_generated_html_inside_date_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path, as_of_date="2026-11-30")
            out_dir = tmp_path / "out"
            body, content_type = build_multipart(
                file_bytes=SAMPLE_EXPORT.read_bytes(), filename="sample.csv"
            )

            with running_web_server(config_path, out_dir) as (host, port):
                status, _, _ = http_request(
                    host,
                    port,
                    "POST",
                    "/generate",
                    body=body,
                    headers={"Content-Type": content_type},
                )
                self.assertEqual(status, 200)

                date_dir = out_dir / "2026-11-30"
                (out_dir / "secret.html").write_text(
                    "<!DOCTYPE html><html><head>"
                    '<meta name="generator" content="stuck-report">'
                    "</head><body>secret-content</body></html>",
                    encoding="utf-8",
                )
                (date_dir / "foreign.html").write_text(
                    "<!DOCTYPE html><html><head></head>"
                    "<body>foreign-content</body></html>",
                    encoding="utf-8",
                )
                (date_dir / "notes.txt").write_text(
                    "notes-content", encoding="utf-8"
                )
                sub_dir = date_dir / "sub"
                sub_dir.mkdir()
                (sub_dir / "index.html").write_text(
                    "<!DOCTYPE html><html><head>"
                    '<meta name="generator" content="stuck-report">'
                    "</head><body>sub-content</body></html>",
                    encoding="utf-8",
                )

                for path in [
                    "/output/2026-11-30/index.html",
                    "/output/2026-11-30/dana-wu.html",
                    "/output/2026-11-30/mike-torres.html",
                ]:
                    with self.subTest(path=path):
                        page_status, _, page_html = http_request(
                            host, port, "GET", path
                        )
                        self.assertEqual(page_status, 200)
                        self.assertIn("stuck-report", page_html)

                for path in [
                    "/output/2026-11-30/missing.html",
                    "/output/2026-11-30/foreign.html",
                    "/output/2026-11-30/notes.txt",
                    "/output/2026-11-30/sub/index.html",
                    "/output/2026-11-30/",
                    "/output/",
                    "/output",
                    "/output/2026-99-99/index.html",
                    "/output/2026-11-30/../secret.html",
                    "/output/2026-11-30/%2e%2e/secret.html",
                    "/output/2026-11-30/..%2fsecret.html",
                    "/output/../../secret.html",
                    "/etc/passwd",
                ]:
                    with self.subTest(blocked=path):
                        blocked_status, _, blocked_html = http_request(
                            host, port, "GET", path
                        )
                        self.assertEqual(blocked_status, 404, path)
                        self.assertNotIn("secret-content", blocked_html)
                        self.assertNotIn("foreign-content", blocked_html)
                        self.assertNotIn("notes-content", blocked_html)
                        self.assertNotIn("sub-content", blocked_html)
                        self.assertNotIn("Traceback", blocked_html)


class WebLaunchTests(unittest.TestCase):
    def test_server_binds_only_to_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            server = web.create_server(
                config_path=tmp_path / "config.json",
                out_dir=tmp_path / "out",
                port=0,
            )
            try:
                host, port = server.server_address
                self.assertEqual(host, "127.0.0.1")
                self.assertGreater(port, 0)
            finally:
                server.server_close()

    def test_main_opens_browser_on_ephemeral_loopback_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path)
            out_dir = tmp_path / "out"
            with mock.patch(
                "stuck_report.web.webbrowser.open",
                side_effect=KeyboardInterrupt,
            ) as open_mock:
                with redirect_stdout(io.StringIO()):
                    returncode = web.main(
                        [
                            "--config",
                            str(config_path),
                            "--out",
                            str(out_dir),
                            "--port",
                            "0",
                        ]
                    )
            self.assertEqual(returncode, 0)
            open_mock.assert_called_once()
            opened_url = open_mock.call_args[0][0]
            parsed = urlsplit(opened_url)
            self.assertEqual(parsed.scheme, "http")
            self.assertEqual(parsed.hostname, "127.0.0.1")
            self.assertIsNotNone(parsed.port)
            self.assertGreater(parsed.port, 0)
            self.assertEqual(parsed.path, "/")
            self.assertFalse(out_dir.exists())

    def test_one_command_no_browser_launch_serves_on_ephemeral_loopback_port(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path)
            out_dir = tmp_path / "out"
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "stuck_report.web",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--port",
                    "0",
                    "--no-browser",
                ],
                cwd=REPO_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            timer = threading.Timer(15, process.kill)
            timer.start()
            try:
                line = process.stdout.readline()
                self.assertIn("http://127.0.0.1:", line)
                match = re.search(r"http://127\.0\.0\.1:(\d+)/", line)
                self.assertIsNotNone(match, line)
                port = int(match.group(1))
                status, _, body = http_request("127.0.0.1", port, "GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("Generate", body)
            finally:
                timer.cancel()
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

    def test_port_bind_failure_and_network_host_flag_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "config.json"
            write_config(config_path)
            out_dir = tmp_path / "out"

            blocker = socket.socket()
            blocker.bind(("127.0.0.1", 0))
            blocker.listen(1)
            occupied_port = blocker.getsockname()[1]
            try:
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "stuck_report.web",
                        "--config",
                        str(config_path),
                        "--out",
                        str(out_dir),
                        "--port",
                        str(occupied_port),
                        "--no-browser",
                    ],
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                )
            finally:
                blocker.close()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("could not start web server", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

            network_result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "stuck_report.web",
                    "--config",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--host",
                    "0.0.0.0",
                    "--no-browser",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(network_result.returncode, 0)
            self.assertNotIn("Traceback", network_result.stderr)
            self.assertIn("--host", network_result.stderr)


if __name__ == "__main__":
    unittest.main()
