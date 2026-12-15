import argparse
import html
import re
import sys
import webbrowser
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from urllib.parse import quote, urlsplit

from .config import load_config
from .dates import parse_iso_date
from .errors import StuckReportError
from .generate import GenerationResult, generate_report, is_tool_created_html, resolve_as_of
from .runtime import check_python_version


BIND_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

BODY_STYLE = "font-family: Arial, sans-serif; color: #222; margin: 24px; max-width: 960px;"
HEADING_STYLE = "font-size: 20px; margin: 0 0 12px;"
SUBHEADING_STYLE = "font-size: 16px; margin: 20px 0 8px;"
PARAGRAPH_STYLE = "margin: 0 0 12px;"
ERROR_STYLE = (
    "margin: 0 0 16px; padding: 12px; border: 1px solid #b00; "
    "background-color: #fee; color: #900;"
)
TABLE_STYLE = "border-collapse: collapse; width: 100%; font-size: 14px;"
CELL_STYLE = (
    "border: 1px solid #ccc; padding: 6px; text-align: left; vertical-align: top;"
)
HEADER_CELL_STYLE = CELL_STYLE + " background-color: #f2f2f2;"

OUTPUT_PATH_RE = re.compile(
    r"^/output/(\d{4}-\d{2}-\d{2})/([A-Za-z0-9][A-Za-z0-9._-]*\.html)$"
)
AS_OF_FIELD_NAMES = {
    "as_of",
    "as_of_date",
    "as_of_override",
    "as_of_date_override",
}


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
        f"<title>{_escape(title)}</title>\n"
        "</head>\n"
        f'<body style="{BODY_STYLE}">\n'
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )


def _not_found_page() -> str:
    return _page(
        "Not Found",
        f'<h1 style="{HEADING_STYLE}">Not Found</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">No page exists at this address.</p>\n'
        f'<p style="{PARAGRAPH_STYLE}"><a href="/">Back to the upload form</a></p>',
    )


def _render_summary_table(summary_rows: List[Tuple[str, str]]) -> str:
    rows_html = "".join(
        "<tr>"
        f'<th style="{HEADER_CELL_STYLE}">{_escape(label)}</th>'
        f'<td style="{CELL_STYLE}">{_escape(value)}</td>'
        "</tr>"
        for label, value in summary_rows
    )
    return (
        f'<table style="{TABLE_STYLE}">\n'
        f"<tbody>{rows_html}</tbody>\n"
        "</table>"
    )


def _home_page(as_of_text: Optional[str], error: Optional[str] = None) -> str:
    error_html = (
        f'<p role="alert" style="{ERROR_STYLE}">{_escape(error)}</p>\n'
        if error
        else ""
    )
    if as_of_text is None:
        as_of_html = (
            f'<p style="{PARAGRAPH_STYLE}">Effective As-of Date: unavailable '
            "until the config is fixed.</p>\n"
        )
    else:
        as_of_html = (
            f'<p style="{PARAGRAPH_STYLE}">'
            f"Effective As-of Date: {_escape(as_of_text)}</p>\n"
        )
    body = (
        f'<h1 style="{HEADING_STYLE}">Stuck Report</h1>\n'
        f"{error_html}"
        f"{as_of_html}"
        '<form method="post" action="/generate" enctype="multipart/form-data">\n'
        f'<p style="{PARAGRAPH_STYLE}">'
        '<label for="export">CSV Export</label><br>'
        '<input id="export" type="file" name="export" accept=".csv,text/csv" required>'
        "</p>\n"
        f'<p style="{PARAGRAPH_STYLE}">'
        '<label for="as_of">As-of Date override (optional, YYYY-MM-DD)</label><br>'
        '<input id="as_of" type="text" name="as_of" placeholder="YYYY-MM-DD" '
        'pattern="\\d{4}-\\d{2}-\\d{2}" inputmode="numeric">'
        "</p>\n"
        '<button type="submit">Generate</button>\n'
        "</form>\n"
    )
    return _page("Stuck Report", body)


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
    links = [
        f'<li><a href="{_escape(index_href)}">Office Manager Index (index.html)</a></li>'
    ]
    for manager_page in result.manager_pages:
        href = (
            f"/output/{quote(date_text)}/"
            f"{quote(manager_page.filename)}"
        )
        links.append(
            f'<li><a href="{_escape(href)}">'
            f"{_escape(manager_page.hiring_manager)}"
            f" ({_escape(manager_page.filename)})</a></li>"
        )

    body = (
        f'<h1 style="{HEADING_STYLE}">Stuck Lists Generated</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: {_escape(date_text)}</p>\n'
        f'<h2 style="{SUBHEADING_STYLE}">Run Summary</h2>\n'
        f"{_render_summary_table(summary_rows)}\n"
        f'<h2 style="{SUBHEADING_STYLE}">Generated Pages</h2>\n'
        f"<ul>{''.join(links)}</ul>\n"
        f'<p style="{PARAGRAPH_STYLE}"><a href="/">Generate another report</a></p>\n'
    )
    return _page("Stuck Lists Generated", body)


def _effective_as_of_or_error(config_path: Path) -> Tuple[Optional[str], Optional[str]]:
    try:
        policy = load_config(config_path)
        as_of = resolve_as_of(None, policy.as_of_date)
        return as_of.isoformat(), None
    except StuckReportError as exc:
        return None, str(exc)


def _parse_multipart_form(
    content_type: Optional[str], body: bytes
) -> Tuple[bytes, Optional[str]]:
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
        delimiter = b"--" + boundary.encode("latin-1")
    except UnicodeEncodeError:
        raise WebValidationError(
            "Upload request is malformed: invalid multipart boundary."
        ) from None

    segments = body.split(delimiter)
    if len(segments) < 3:
        raise WebValidationError(
            "Upload request is malformed: no multipart parts were found."
        )
    if not segments[-1].startswith(b"--"):
        raise WebValidationError(
            "Upload request is malformed: missing closing multipart boundary."
        )

    export_bytes: Optional[bytes] = None
    export_filename: Optional[str] = None
    as_of_value: Optional[str] = None

    for segment in segments[1:-1]:
        if segment.startswith(b"\r\n"):
            segment = segment[2:]
        elif segment.startswith(b"\n"):
            segment = segment[1:]
        else:
            raise WebValidationError(
                "Upload request is malformed: invalid multipart part."
            )
        if segment.endswith(b"\r\n"):
            segment = segment[:-2]
        elif segment.endswith(b"\n"):
            segment = segment[:-1]

        if b"\r\n\r\n" in segment:
            header_bytes, payload = segment.split(b"\r\n\r\n", 1)
        elif b"\n\n" in segment:
            header_bytes, payload = segment.split(b"\n\n", 1)
        else:
            raise WebValidationError(
                "Upload request is malformed: part is missing headers."
            )

        disposition = None
        for line in header_bytes.decode("latin-1").splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip().lower() == "content-disposition":
                    disposition = value.strip()
        if not disposition:
            raise WebValidationError(
                "Upload request is malformed: part is missing Content-Disposition."
            )
        disposition_message = Message()
        disposition_message["Content-Disposition"] = disposition
        if disposition_message.get_content_disposition() != "form-data":
            raise WebValidationError(
                "Upload request is malformed: invalid form part."
            )
        field_name = disposition_message.get_param(
            "name", header="Content-Disposition"
        )
        filename = disposition_message.get_param(
            "filename", header="Content-Disposition"
        )

        if filename is not None or field_name == "export":
            if export_bytes is not None:
                raise WebValidationError(
                    "Upload request must include exactly one CSV Export file."
                )
            export_bytes = payload
            export_filename = filename if isinstance(filename, str) else ""
        elif field_name in AS_OF_FIELD_NAMES:
            try:
                as_of_value = payload.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise WebValidationError(
                    "As-of Date override must be valid UTF-8 text."
                ) from None

    if export_bytes is None or not export_filename or not export_filename.strip():
        raise WebValidationError("Please choose a CSV Export file to upload.")
    return export_bytes, as_of_value


class StuckReportHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, config_path, out_dir):
        super().__init__(server_address, StuckReportRequestHandler)
        self.config_path = Path(config_path)
        self.out_dir = Path(out_dir)


class StuckReportRequestHandler(BaseHTTPRequestHandler):
    server_version = "StuckReport"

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
            export_bytes, as_of_value = _parse_multipart_form(content_type, body)
            try:
                export_text = export_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise WebValidationError(
                    "Uploaded CSV Export must be UTF-8 encoded text."
                ) from None
            override = as_of_value.strip() if as_of_value is not None else None
            if override == "":
                override = None
            result = generate_report(
                export_text,
                config=self.server.config_path,
                as_of_override=override,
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
                    f'<h1 style="{HEADING_STYLE}">Error</h1>\n'
                    f'<p role="alert" style="{ERROR_STYLE}">'
                    "An unexpected error occurred while generating the Stuck Lists."
                    "</p>",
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
        description="Start the local Stuck Report web app.",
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
