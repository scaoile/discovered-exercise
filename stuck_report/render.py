import datetime as dt
import html
import re
import unicodedata
from typing import Dict, List, Optional

from .policy import ApplicationException, EvaluationOutcome, StuckApplication


GENERATOR_MARKER = "stuck-report"
GENERATOR_META = f'<meta name="generator" content="{GENERATOR_MARKER}">'

BODY_STYLE = "font-family: Arial, sans-serif; color: #222; margin: 24px;"
HEADING_STYLE = "font-size: 20px; margin: 0 0 8px;"
PARAGRAPH_STYLE = "margin: 0 0 16px;"
TABLE_STYLE = "border-collapse: collapse; width: 100%; font-size: 14px;"
CELL_STYLE = "border: 1px solid #ccc; padding: 6px; text-align: left; vertical-align: top;"
HEADER_CELL_STYLE = CELL_STYLE + " background-color: #f2f2f2;"

COLUMNS = [
    "Candidate",
    "Email",
    "Job Title",
    "Status",
    "Stuck Reason",
    "Days Stuck",
    "Suggested Next Action",
    "Assessment Score",
]


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _slugify_hiring_manager(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "manager"


def build_hiring_manager_filenames(hiring_manager_lists) -> Dict[str, str]:
    filenames: Dict[str, str] = {}
    used = {"index"}
    for hiring_manager_list in hiring_manager_lists:
        base = _slugify_hiring_manager(hiring_manager_list.hiring_manager)
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}-{suffix}"
            suffix += 1
        used.add(candidate)
        filenames[hiring_manager_list.hiring_manager] = f"{candidate}.html"
    return filenames


def _page(title: str, body_html: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"{GENERATOR_META}\n"
        f"<title>{_escape(title)}</title>\n"
        "</head>\n"
        f'<body style="{BODY_STYLE}">\n'
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )


def _render_items_or_none(items_html: str) -> str:
    return f"<ul>{items_html}</ul>" if items_html else "<p>None</p>"


def _render_table(headers: List[str], rows: List[List[object]]) -> str:
    header_cells = "".join(
        f'<th style="{HEADER_CELL_STYLE}">{_escape(column)}</th>' for column in headers
    )
    body_rows = "".join(
        "<tr>"
        + "".join(f'<td style="{CELL_STYLE}">{_escape(cell)}</td>' for cell in row)
        + "</tr>"
        for row in rows
    )
    return (
        f'<table style="{TABLE_STYLE}">\n'
        f"<thead><tr>{header_cells}</tr></thead>\n"
        f"<tbody>{body_rows}</tbody>\n"
        "</table>"
    )


def _render_exception_table(exceptions: List[ApplicationException]) -> str:
    if not exceptions:
        return "<p>None</p>"
    return _render_table(
        [
            "Line",
            "Candidate",
            "Email",
            "Job Title",
            "Hiring Manager",
            "Status",
            "Status Date",
            "Reason",
        ],
        [
            [
                exception.line_number,
                exception.candidate_name,
                exception.email,
                exception.job_title,
                exception.hiring_manager,
                exception.status,
                exception.status_date_raw,
                exception.reason,
            ]
            for exception in exceptions
        ],
    )


def render_hiring_manager_page(
    hiring_manager: str, applications: List[StuckApplication], as_of: dt.date
) -> str:
    rows = []
    for application in applications:
        days = "unknown" if application.days_stuck is None else str(application.days_stuck)
        score = application.assessment_score.strip()
        rows.append(
            [
                application.candidate_name,
                application.email,
                application.job_title,
                application.status,
                application.stuck_reason,
                days,
                application.suggested_next_action,
                score,
            ]
        )

    body_html = (
        f'<h1 style="{HEADING_STYLE}">Stuck List: {_escape(hiring_manager)}</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: {_escape(as_of.isoformat())}</p>\n'
        f"{_render_table(COLUMNS, rows)}"
    )
    return _page(f"Stuck List - {hiring_manager}", body_html)


def render_index(
    outcome: EvaluationOutcome,
    hiring_manager_filenames: Dict[str, str],
    foreign_files: Optional[List[str]] = None,
) -> str:
    ignored_extra_columns = (
        ", ".join(outcome.ignored_extra_columns)
        if outcome.ignored_extra_columns
        else "None"
    )
    if foreign_files is None:
        foreign_files = list(getattr(outcome, "foreign_files", []) or [])
    foreign_files_text = ", ".join(foreign_files) if foreign_files else "None"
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
        ("Hiring Manager pages generated", str(len(outcome.hiring_manager_lists))),
        (
            "Zero-stuck Hiring Managers",
            str(len(outcome.zero_stuck_hiring_managers)),
        ),
        ("Data Notes", str(len(outcome.data_notes))),
        ("Ignored extra columns", ignored_extra_columns),
        ("Foreign files", foreign_files_text),
    ]
    summary_html = "".join(
        "<tr>"
        f'<th style="{HEADER_CELL_STYLE}">{_escape(label)}</th>'
        f'<td style="{CELL_STYLE}">{_escape(value)}</td>'
        "</tr>"
        for label, value in summary_rows
    )

    links_html = "".join(
        "<li>"
        f'<a href="{_escape(hiring_manager_filenames[hiring_manager_list.hiring_manager])}">'
        f"{_escape(hiring_manager_list.hiring_manager)}</a>"
        "</li>"
        for hiring_manager_list in outcome.hiring_manager_lists
    )
    links_list_html = _render_items_or_none(links_html)

    if outcome.zero_stuck_hiring_managers:
        zero_stuck_html = "<ul>" + "".join(
            f"<li>{_escape(hiring_manager)}</li>"
            for hiring_manager in outcome.zero_stuck_hiring_managers
        ) + "</ul>"
    else:
        zero_stuck_html = "<p>None</p>"

    if outcome.data_notes:
        data_notes_html = _render_table(
            [
                "Line",
                "Candidate",
                "Email",
                "Job Title",
                "Hiring Manager",
                "Status",
                "Assessment Score",
                "Data Note",
            ],
            [
                [
                    note.line_number,
                    note.candidate_name,
                    note.email,
                    note.job_title,
                    note.hiring_manager,
                    note.status,
                    note.assessment_score,
                    note.message,
                ]
                for note in outcome.data_notes
            ],
        )
    else:
        data_notes_html = "<p>None</p>"

    duplicate_items = "".join(
        "<li>"
        f"Line {duplicate.line_number} duplicates line {duplicate.original_line_number}: "
        f"{_escape(duplicate.candidate_name)} ({_escape(duplicate.email)}), "
        f"{_escape(duplicate.job_title)} - exact duplicate row dropped"
        "</li>"
        for duplicate in outcome.exact_duplicates
    )
    duplicates_html = _render_items_or_none(duplicate_items)

    conflict_tables = []
    for conflict in outcome.conflicts:
        headers = [
            "Line",
            "Candidate",
            "Email",
            "Job Title",
            "Hiring Manager",
            "Status",
            "Status Date",
            "Assessment Score",
        ]
        has_extra_values = any(
            any(value for value in row.extra_values) for row in conflict.rows
        )
        if has_extra_values:
            headers.append("Extra Column Values")
        rows = []
        for row in conflict.rows:
            cells = [
                row.line_number,
                row.candidate_name,
                row.email,
                row.job_title,
                row.hiring_manager,
                row.status,
                row.status_date_raw,
                row.assessment_score,
            ]
            if has_extra_values:
                cells.append(" | ".join(row.extra_values))
            rows.append(cells)
        line_numbers = ", ".join(str(row.line_number) for row in conflict.rows)
        conflict_tables.append(
            f"<h3>Conflict at lines {_escape(line_numbers)}</h3>\n"
            f"{_render_table(headers, rows)}"
        )
    conflicts_html = (
        "<p>Rows for the same Application disagree on one or more fields; the "
        "Application is excluded from Hiring Manager lists until reviewed.</p>\n"
        + "\n".join(conflict_tables)
        if conflict_tables
        else "<p>None</p>"
    )

    malformed_items = "".join(
        "<li>"
        f"Line {row.line_number}: {_escape(row.reason)}"
        + (
            f" (row values: {' | '.join(_escape(value) for value in row.raw_fields)})"
            if row.raw_fields
            else ""
        )
        + "</li>"
        for row in outcome.malformed_rows
    )
    malformed_html = _render_items_or_none(malformed_items)

    body_html = (
        f'<h1 style="{HEADING_STYLE}">Office Manager Index</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: {_escape(outcome.as_of.isoformat())}</p>\n'
        f'<h2>Run Summary</h2>\n'
        f'<table style="{TABLE_STYLE}">\n'
        f"<tbody>{summary_html}</tbody>\n"
        "</table>\n"
        "<h2>Stuck Lists</h2>\n"
        f"{links_list_html}\n"
        "<h2>No stuck candidates this week</h2>\n"
        f"{zero_stuck_html}\n"
        "<h2>Dropped Exact Duplicates</h2>\n"
        f"{duplicates_html}\n"
        "<h2>Conflicts</h2>\n"
        f"{conflicts_html}\n"
        "<h2>Exceptions: Missing Hiring Manager</h2>\n"
        f"{_render_exception_table(outcome.missing_hiring_managers)}\n"
        "<h2>Exceptions: Missing Status Date</h2>\n"
        f"{_render_exception_table(outcome.missing_status_dates)}\n"
        "<h2>Exceptions: Invalid or Ambiguous Status Date</h2>\n"
        f"{_render_exception_table(outcome.invalid_status_dates)}\n"
        "<h2>Exceptions: Unknown Status</h2>\n"
        f"{_render_exception_table(outcome.unknown_statuses)}\n"
        "<h2>Exceptions: Malformed Row</h2>\n"
        f"{malformed_html}\n"
        "<h2>Data Notes</h2>\n"
        f"{data_notes_html}"
    )
    return _page("Office Manager Index", body_html)
