import argparse
import html
import re
import sys
import webbrowser
from dataclasses import dataclass
from email import policy as email_policy
from email.message import Message
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from urllib.parse import quote, urlsplit

from .dates import parse_iso_date
from .errors import StuckReportError
from .generate import (
    GenerationResult,
    effective_as_of,
    generate_report,
    is_tool_created_html,
)
from .runtime import check_python_version
from .ui import (
    ALERT_STYLE,
    BODY_STYLE,
    BRAND_STYLE,
    BUTTON_PRIMARY_STYLE,
    BUTTON_SECONDARY_STYLE,
    CAPTION_STYLE,
    FIELD_STYLE,
    H1_STYLE,
    HEADER_STRIP_STYLE,
    INPUT_STYLE,
    PAGE_SHELL_STYLE,
    PARAGRAPH_STYLE,
    PRIVACY_STYLE,
    RESULTS_BAND_STYLE,
    SUMMARY_LABEL_STYLE,
    SUMMARY_TABLE_STYLE,
    SUMMARY_VALUE_STYLE,
    TABLE_SCROLL_STYLE,
    UTILITY_ROW_STYLE,
    embedded_css,
)


BIND_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

OUTPUT_PATH_RE = re.compile(
    r"^/output/(\d{4}-\d{2}-\d{2})/([A-Za-z0-9][A-Za-z0-9._-]*\.html)$"
)


@dataclass(frozen=True)
class UploadForm:
    export_bytes: bytes
    export_filename: str
    as_of_override: Optional[str]


class WebValidationError(StuckReportError):
    pass


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _page(title: str, body_html: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_escape(title)}</title>\n"
        f"<style>{embedded_css(include_print=False)}</style>\n"
        "</head>\n"
        f'<body style="{BODY_STYLE}">\n'
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )


def _site_header() -> str:
    return (
        f'<header class="site-header" style="{HEADER_STRIP_STYLE}">\n'
        f'<div class="utility-row" style="{UTILITY_ROW_STYLE}">\n'
        f'<span style="{BRAND_STYLE}">Stuck Lists</span>\n'
        f'<span style="{PRIVACY_STYLE}">'
        "Local only — candidate data stays on this computer</span>\n"
        "</div>\n"
        "</header>\n"
    )


def _not_found_page() -> str:
    body = (
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f"{_site_header()}"
        "<main>\n"
        f'<h1 style="{H1_STYLE}">Not Found</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">No page exists at this address.</p>\n'
        f'<p style="{PARAGRAPH_STYLE}"><a class="button-secondary" '
        f'href="/" style="{BUTTON_SECONDARY_STYLE}">Back to the upload form</a></p>\n'
        "</main>\n"
        "</div>"
    )
    return _page("Not Found", body)


def _render_summary_table(
    summary_rows: List[Tuple[str, str]], date_text: str
) -> str:
    rows_html = "".join(
        "<tr>"
        f'<th scope="row" style="{SUMMARY_LABEL_STYLE}">{_escape(label)}</th>'
        f'<td style="{SUMMARY_VALUE_STYLE}">{_escape(value)}</td>'
        "</tr>"
        for label, value in summary_rows
    )
    inner = (
        f'<table style="{SUMMARY_TABLE_STYLE}">\n'
        f'<caption style="{CAPTION_STYLE}">Run Summary for As-of Date '
        f"{_escape(date_text)}</caption>\n"
        f"<tbody>{rows_html}</tbody>\n"
        "</table>"
    )
    return (
        f'<div class="table-scroll" role="region" aria-label="Run Summary" '
        f'tabindex="0" style="{TABLE_SCROLL_STYLE}">\n'
        f"{inner}\n"
        "</div>"
    )


def _home_page(as_of_text: Optional[str], error: Optional[str] = None) -> str:
    error_html = ""
    described_by = "form-help"
    if error:
        described_by = "validation-error"
        error_html = (
            f'<div class="alert" role="alert" id="validation-error" '
            f'tabindex="-1" style="{ALERT_STYLE}">\n'
            '<p style="margin: 0 0 4px; font-weight: 700; color: #9E2F3C;">'
            "Nothing was generated</p>\n"
            f'<p style="margin: 0;">{_escape(error)}</p>\n'
            "</div>\n"
        )
    if as_of_text is None:
        as_of_html = (
            f'<p style="margin: 0 0 16px; font-weight: 700;">'
            "Effective As-of Date: unavailable until the config is fixed.</p>\n"
        )
    else:
        as_of_html = (
            f'<p style="margin: 0 0 16px; font-weight: 700;">'
            f"Effective As-of Date: {_escape(as_of_text)}</p>\n"
        )
    body = (
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f"{_site_header()}"
        "<main>\n"
        f'<h1 style="{H1_STYLE}">Stuck Lists</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">Upload this week\'s Discovered '
        "Export to build a Stuck List for each Hiring Manager. Everything "
        "runs on this computer.</p>\n"
        f"{error_html}"
        f'<form method="post" action="/generate" enctype="multipart/form-data" '
        f'aria-describedby="{described_by}">\n'
        f'<p id="form-help" class="help" style="margin: 0 0 16px;">'
        "Generate writes the Office Manager Index and Hiring Manager pages "
        "into the local output folder.</p>\n"
        f'<fieldset class="field" style="{FIELD_STYLE}">\n'
        "<legend>Upload the Export</legend>\n"
        '<label for="export">CSV Export</label>\n'
        f'<input id="export" type="file" name="export" accept=".csv,text/csv" '
        f'required aria-describedby="export-help" style="{INPUT_STYLE}">\n'
        '<p id="export-help" class="help" style="margin: 8px 0 0; '
        'color: #465761; font-size: 14px;">Choose the one weekly CSV Export '
        "from Discovered.</p>\n"
        "</fieldset>\n"
        f'<fieldset class="field" style="{FIELD_STYLE}">\n'
        "<legend>Check the As-of Date</legend>\n"
        f"{as_of_html}"
        '<label for="as_of">As-of Date override (optional, YYYY-MM-DD)</label>\n'
        f'<input id="as_of" type="text" name="as_of" placeholder="YYYY-MM-DD" '
        'pattern="\\d{4}-\\d{2}-\\d{2}" inputmode="numeric" '
        f'aria-describedby="as-of-help" style="{INPUT_STYLE}">\n'
        '<p id="as-of-help" class="help" style="margin: 8px 0 0; '
        'color: #465761; font-size: 14px;">Leave blank to use the effective '
        "As-of Date shown above.</p>\n"
        "</fieldset>\n"
        f'<p class="form-actions" style="margin: 24px 0 0;">'
        f'<button class="button-primary" type="submit" '
        f'style="{BUTTON_PRIMARY_STYLE}">Generate</button></p>\n'
        "</form>\n"
        "</main>\n"
        "</div>"
    )
    return _page("Stuck Lists", body)


def _results_page(result: GenerationResult) -> str:
    outcome = result.outcome
    date_text = result.as_of.isoformat()
    ignored_extra_columns = (
        ", ".join(outcome.ignored_extra_columns)
        if outcome.ignored_extra_columns
        else "None"
    )
    foreign_files_text = (
        ", ".join(result.foreign_files) if result.foreign_files else "None"
    )
    summary_rows = [
        ("Rows read", str(outcome.rows_read)),
        ("Exact Duplicates dropped", str(len(outcome.exact_duplicates))),
        ("Conflicts", str(len(outcome.conflicts))),
        (
            "Missing Hiring Manager Exceptions",
            str(len(outcome.missing_hiring_managers)),
        ),
        (
            "Missing Status Date Exceptions",
            str(len(outcome.missing_status_dates)),
        ),
        (
            "Invalid or Ambiguous Status Date Exceptions",
            str(len(outcome.invalid_status_dates)),
        ),
        ("Unknown Status Exceptions", str(len(outcome.unknown_statuses))),
        ("Malformed Row Exceptions", str(len(outcome.malformed_rows))),
        ("Stuck Applications", str(len(outcome.stuck_applications))),
        (
            "Hiring Managers with Stuck Applications",
            str(len(outcome.hiring_manager_lists)),
        ),
        (
            "Hiring Manager pages generated",
            str(len(result.manager_pages)),
        ),
        (
            "Zero-stuck Hiring Managers",
            str(len(outcome.zero_stuck_hiring_managers)),
        ),
        ("Data Notes", str(len(outcome.data_notes))),
        ("Ignored extra columns", ignored_extra_columns),
        ("Foreign files", foreign_files_text),
    ]

    index_href = f"/output/{quote(date_text)}/index.html"
    manager_links = []
    for manager_page in result.manager_pages:
        href = (
            f"/output/{quote(date_text)}/"
            f"{quote(manager_page.filename)}"
        )
        manager_links.append(
            f'<li><a href="{_escape(href)}">'
            f"{_escape(manager_page.hiring_manager)} "
            f'<span style="font-weight: 400; color: #465761;">'
            f"({_escape(manager_page.filename)})</span></a></li>"
        )
    manager_list_html = (
        f'<ul class="ledger-list">{"".join(manager_links)}</ul>'
        if manager_links
        else "<p>No Hiring Manager pages were generated this week.</p>"
    )

    body = (
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f"{_site_header()}"
        "<main>\n"
        f'<h1 style="{H1_STYLE}">Stuck Lists Generated</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: {_escape(date_text)}</p>\n'
        f'<section class="results-band" style="{RESULTS_BAND_STYLE}">\n'
        f'<p style="margin: 0 0 12px;"><a class="button-primary" '
        f'href="{_escape(index_href)}" style="{BUTTON_PRIMARY_STYLE}">'
        "Open Office Manager Index</a></p>\n"
        '<p style="margin: 0 0 16px;">The Office Manager Index shows the Run '
        "Summary, Exceptions, Data Notes, and links to each Hiring Manager "
        "Stuck List.</p>\n"
        '<h2 style="margin-top: 8px;">Run Summary</h2>\n'
        f"{_render_summary_table(summary_rows, date_text)}\n"
        "</section>\n"
        "<h2>Generated Pages</h2>\n"
        f"{manager_list_html}\n"
        f'<p style="margin: 24px 0 0;"><a class="button-secondary" '
        f'href="/" style="{BUTTON_SECONDARY_STYLE}">'
        "Generate more Stuck Lists</a></p>\n"
        "</main>\n"
        "</div>"
    )
    return _page("Stuck Lists Generated", body)


def _effective_as_of_or_error(config_path: Path) -> Tuple[Optional[str], Optional[str]]:
    try:
        return effective_as_of(config_path).isoformat(), None
    except StuckReportError as exc:
        return None, str(exc)


def _parse_multipart_form(
    content_type: Optional[str], body: bytes
) -> UploadForm:
    if not content_type:
        raise WebValidationError(
            "Request must be a multipart/form-data upload with one CSV Export."
        )
    type_message = Message()
    type_message["Content-Type"] = content_type
    if type_message.get_content_type().lower() != "multipart/form-data":
        raise WebValidationError(
            "Request must be a multipart/form-data upload with one CSV Export."
        )
    boundary = type_message.get_param("boundary")
    if not boundary or not isinstance(boundary, str):
        raise WebValidationError(
            "Upload request is malformed: missing multipart boundary."
        )
    try:
        content_type_bytes = content_type.encode("latin-1")
    except UnicodeEncodeError:
        raise WebValidationError(
            "Upload request is malformed: invalid multipart header."
        ) from None

    raw_message = (
        b"Content-Type: "
        + content_type_bytes
        + b"\r\nMIME-Version: 1.0\r\n\r\n"
        + body
    )
    message = BytesParser(policy=email_policy.default).parsebytes(raw_message)
    if message.defects or not message.is_multipart():
        raise WebValidationError(
            "Upload request is malformed: invalid multipart form data."
        )
    parts = list(message.iter_parts())
    if not parts:
        raise WebValidationError(
            "Upload request is malformed: no multipart parts were found."
        )

    export_bytes: Optional[bytes] = None
    export_filename: Optional[str] = None
    as_of_value: Optional[str] = None
    as_of_seen = False

    for part in parts:
        if part.defects:
            raise WebValidationError(
                "Upload request is malformed: invalid multipart part."
            )
        if part.get_content_disposition() != "form-data":
            raise WebValidationError(
                "Upload request is malformed: invalid form part."
            )
        field_name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        payload = part.get_payload(decode=True)
        if payload is None:
            payload = b""

        if filename is not None or field_name == "export":
            if export_bytes is not None:
                raise WebValidationError(
                    "Upload request must include exactly one CSV Export file."
                )
            export_bytes = payload
            export_filename = filename if isinstance(filename, str) else ""
        elif field_name == "as_of":
            if as_of_seen:
                raise WebValidationError(
                    "Upload request included more than one As-of Date override."
                )
            as_of_seen = True
            try:
                as_of_value = payload.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise WebValidationError(
                    "As-of Date override must be valid UTF-8 text."
                ) from None

    if export_bytes is None or not export_filename or not export_filename.strip():
        raise WebValidationError("Please choose a CSV Export file to upload.")
    override = as_of_value.strip() if as_of_value is not None else None
    if override == "":
        override = None
    return UploadForm(
        export_bytes=export_bytes,
        export_filename=export_filename,
        as_of_override=override,
    )


class StuckReportHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, config_path, out_dir):
        super().__init__(server_address, StuckReportRequestHandler)
        self.config_path = Path(config_path)
        self.out_dir = Path(out_dir)


class StuckReportRequestHandler(BaseHTTPRequestHandler):
    server_version = "StuckLists"

    def log_message(self, format, *args):
        return

    def _send_html(self, status: int, body: str):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_not_found(self):
        self._send_html(404, _not_found_page())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self._handle_home()
            return
        if path.startswith("/output/"):
            self._serve_output(path)
            return
        self._send_not_found()

    def do_POST(self):
        path = urlsplit(self.path).path
        if path != "/generate":
            self._send_not_found()
            return
        try:
            body = self._read_body()
            content_type = self.headers.get("Content-Type")
            upload = _parse_multipart_form(content_type, body)
            try:
                export_text = upload.export_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise WebValidationError(
                    "Uploaded CSV Export must be UTF-8 encoded text."
                ) from None
            result = generate_report(
                export_text,
                config=self.server.config_path,
                as_of_override=upload.as_of_override,
                out_dir=self.server.out_dir,
                as_of_label="As-of Date override",
            )
        except StuckReportError as exc:
            as_of_text, _ = _effective_as_of_or_error(self.server.config_path)
            self._send_html(400, _home_page(as_of_text, str(exc)))
            return
        except Exception:
            self._send_html(
                500,
                _page(
                    "Error",
                    f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
                    f"{_site_header()}"
                    "<main>\n"
                    f'<h1 style="{H1_STYLE}">Error</h1>\n'
                    f'<div class="alert" role="alert" style="{ALERT_STYLE}">'
                    "An unexpected error occurred while generating the Stuck Lists."
                    "</div>\n"
                    "</main>\n"
                    "</div>",
                ),
            )
            return
        self._send_html(200, _results_page(result))

    def _read_body(self) -> bytes:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise WebValidationError(
                "Upload request is missing its Content-Length header."
            )
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise WebValidationError(
                "Upload request has an invalid Content-Length header."
            ) from None
        if length <= 0:
            raise WebValidationError(
                "Upload request did not include a CSV Export file."
            )
        try:
            body = self.rfile.read(length)
        except OSError as exc:
            raise WebValidationError(
                f"Could not read the uploaded CSV Export: {exc}"
            ) from None
        if len(body) != length:
            raise WebValidationError("Uploaded CSV Export was incomplete.")
        return body

    def _handle_home(self):
        as_of_text, error = _effective_as_of_or_error(self.server.config_path)
        self._send_html(200, _home_page(as_of_text, error))

    def _serve_output(self, path: str):
        match = OUTPUT_PATH_RE.fullmatch(path)
        if not match:
            self._send_not_found()
            return
        date_text, filename = match.groups()
        if ".." in filename:
            self._send_not_found()
            return
        try:
            parsed_date = parse_iso_date(date_text)
        except ValueError:
            self._send_not_found()
            return
        if parsed_date.isoformat() != date_text:
            self._send_not_found()
            return
        base_dir = self.server.out_dir.resolve()
        date_dir = (base_dir / date_text).resolve()
        if date_dir.parent != base_dir:
            self._send_not_found()
            return
        target = (date_dir / filename).resolve()
        if target.parent != date_dir:
            self._send_not_found()
            return
        if not target.is_file() or not is_tool_created_html(target):
            self._send_not_found()
            return
        try:
            page_html = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            self._send_not_found()
            return
        self._send_html(200, page_html)


def create_server(
    config_path: Path = Path("config.json"),
    out_dir: Path = Path("output"),
    port: int = DEFAULT_PORT,
) -> StuckReportHTTPServer:
    return StuckReportHTTPServer((BIND_HOST, port), config_path, out_dir)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if not check_python_version():
        return 1
    parser = argparse.ArgumentParser(
        prog="stuck_report.web",
        description="Start the local Stuck Lists web app.",
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to the JSON policy config (default: config.json)",
    )
    parser.add_argument(
        "--out",
        default="output",
        help="Base output directory (default: output)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="Loopback port to bind (default: 8000; 0 picks a free port)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the browser automatically",
    )
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        print(
            f"Error: port must be between 0 and 65535, got {args.port}",
            file=sys.stderr,
        )
        return 1
    try:
        server = create_server(Path(args.config), Path(args.out), args.port)
    except OSError as exc:
        print(
            f"Error: could not start web server on {BIND_HOST}:{args.port}: {exc}",
            file=sys.stderr,
        )
        return 1
    host, port = server.server_address
    url = f"http://{host}:{port}/"
    print(f"Stuck Report web app running at {url}", flush=True)
    try:
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
