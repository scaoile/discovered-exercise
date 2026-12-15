import datetime as dt
import html
import re
import unicodedata
from typing import Dict, List, Optional

from .policy import ApplicationException, EvaluationOutcome, StuckApplication
from .ui import (
    BODY_STYLE,
    BRAND_STYLE,
    CAPTION_STYLE,
    CELL_STYLE,
    COPY_HINT_STYLE,
    DAYS_CELL_STYLE,
    DAYS_HEADER_STYLE,
    GROUP_HEADING_STYLE,
    H1_STYLE,
    HEADER_CELL_STYLE,
    HEADER_STRIP_STYLE,
    MUTED_PARAGRAPH_STYLE,
    PAGE_SHELL_STYLE,
    PARAGRAPH_STYLE,
    PRIVACY_STYLE,
    ROW_ALT,
    SUMMARY_LABEL_STYLE,
    SUMMARY_TABLE_STYLE,
    SUMMARY_VALUE_STYLE,
    TABLE_SCROLL_STYLE,
    TABLE_STYLE,
    UTILITY_ROW_STYLE,
    WHITE,
    embedded_css,
)


GENERATOR_MARKER = "stuck-report"
GENERATOR_META = f'<meta name="generator" content="{GENERATOR_MARKER}">'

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


def _page(title: str, body_html: str, include_print: bool = True) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"{GENERATOR_META}\n"
        f"<title>{_escape(title)}</title>\n"
        f"<style>{embedded_css(include_print=include_print)}</style>\n"
        "</head>\n"
        f'<body style="{BODY_STYLE}">\n'
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )


def _render_items_or_none(items_html: str) -> str:
    return f"<ul>{items_html}</ul>" if items_html else "<p>None</p>"


def _render_scroller(region_label: str, inner_html: str) -> str:
    return (
        f'<div class="table-scroll" role="region" '
        f'aria-label="{_escape(region_label)}" tabindex="0" '
        f'style="{TABLE_SCROLL_STYLE}">\n'
        f"{inner_html}\n"
        "</div>"
    )


def _render_table(
    headers: List[str],
    rows: List[List[object]],
    caption: Optional[str] = None,
    tone: Optional[str] = None,
) -> str:
    table_style = TABLE_STYLE
    header_style = HEADER_CELL_STYLE
    if tone == "exception":
        table_style += " border-left: 4px solid #9E2F3C;"
        header_style = HEADER_CELL_STYLE + " background-color: #F8E8EA;"
    elif tone == "note":
        table_style += " border-left: 4px solid #0E5A6B;"
    header_cells = "".join(
        f'<th scope="col" style="{header_style}">{_escape(column)}</th>'
        for column in headers
    )
    body_rows = []
    for row_index, row in enumerate(rows):
        row_background = ROW_ALT if row_index % 2 else WHITE
        cells = "".join(
            f'<td style="{CELL_STYLE} background-color: {row_background};">'
            f"{_escape(cell)}</td>"
            for cell in row
        )
        body_rows.append(f"<tr>{cells}</tr>")
    caption_html = (
        f'<caption style="{CAPTION_STYLE}">{_escape(caption)}</caption>\n'
        if caption
        else ""
    )
    inner = (
        f'<table style="{table_style}">\n'
        f"{caption_html}"
        f"<thead><tr>{header_cells}</tr></thead>\n"
        f"<tbody>{''.join(body_rows)}</tbody>\n"
        "</table>"
    )
    return _render_scroller(caption or "Data table", inner)


def _render_summary_table(
    summary_rows: List[tuple], as_of: dt.date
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
        f'<caption style="{CAPTION_STYLE}">'
        f"Run Summary for As-of Date {_escape(as_of.isoformat())}</caption>\n"
        f"<tbody>{rows_html}</tbody>\n"
        "</table>"
    )
    return _render_scroller("Run Summary", inner)


def _render_exception_table(
    exceptions: List[ApplicationException], caption: str
) -> str:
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
        caption=caption,
        tone="exception",
    )


def render_hiring_manager_page(
    hiring_manager: str, applications: List[StuckApplication], as_of: dt.date
) -> str:
    header_cells = "".join(
        f'<th scope="col" '
        f'style="{DAYS_HEADER_STYLE if column == "Days Stuck" else HEADER_CELL_STYLE}">'
        f"{_escape(column)}</th>"
        for column in COLUMNS
    )

    rows = []
    for row_index, application in enumerate(applications):
        days = "unknown" if application.days_stuck is None else str(application.days_stuck)
        score = application.assessment_score.strip()
        row_background = ROW_ALT if row_index % 2 else WHITE
        cell_style = f"{CELL_STYLE} background-color: {row_background};"
        cells = [
            f'<td style="{cell_style}">{_escape(application.candidate_name)}</td>',
            f'<td style="{cell_style}">{_escape(application.email)}</td>',
            f'<td style="{cell_style}">{_escape(application.job_title)}</td>',
            f'<td style="{cell_style}">{_escape(application.status)}</td>',
            f'<td style="{cell_style}">{_escape(application.stuck_reason)}</td>',
            f'<td style="{DAYS_CELL_STYLE}">{_escape(days)}</td>',
            f'<td style="{cell_style}">{_escape(application.suggested_next_action)}</td>',
            f'<td style="{cell_style}">{_escape(score)}</td>',
        ]
        rows.append("<tr>" + "".join(cells) + "</tr>")

    table_html = (
        f'<table class="work-order" style="{TABLE_STYLE}">\n'
        f'<caption style="{CAPTION_STYLE}">Stuck Applications for '
        f"{_escape(hiring_manager)}, ordered longest stuck first; "
        "applications with unknown days appear last.</caption>\n"
        f"<thead><tr>{header_cells}</tr></thead>\n"
        f"<tbody>{''.join(rows)}</tbody>\n"
        "</table>"
    )
    table_region = _render_scroller(
        f"Stuck Applications for {hiring_manager}", table_html
    )

    body_html = (
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f'<header class="site-header" style="{HEADER_STRIP_STYLE}">\n'
        f'<div class="utility-row" style="{UTILITY_ROW_STYLE}">\n'
        f'<span style="{BRAND_STYLE}">Stuck Lists</span>\n'
        f'<span class="no-print" style="{PRIVACY_STYLE}">'
        "Local only — candidate data stays on this computer</span>\n"
        "</div>\n"
        f'<h1 style="{H1_STYLE}">Stuck List: {_escape(hiring_manager)}</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: {_escape(as_of.isoformat())}</p>\n'
        f'<p class="no-print" style="{COPY_HINT_STYLE}">'
        "Longest stuck first; applications with unknown days appear last. "
        "Select the table and copy it into Gmail or Outlook — the inline "
        "table styling keeps its borders and readable columns.</p>\n"
        "</header>\n"
        "<main>\n"
        f"{table_region}\n"
        "</main>\n"
        "</div>"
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
        foreign_files = []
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
    summary_html = _render_summary_table(summary_rows, outcome.as_of)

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
            caption="Non-blocking Data Notes",
            tone="note",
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
            f"{_render_table(headers, rows, caption=f'Conflict rows at lines {line_numbers}', tone='exception')}"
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
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f'<header class="site-header" style="{HEADER_STRIP_STYLE}">\n'
        f'<div class="utility-row" style="{UTILITY_ROW_STYLE}">\n'
        f'<span style="{BRAND_STYLE}">Stuck Lists</span>\n'
        f'<span style="{PRIVACY_STYLE}">'
        "Local only — candidate data stays on this computer</span>\n"
        "</div>\n"
        f'<h1 style="{H1_STYLE}">Office Manager Index</h1>\n'
        f'<p style="{PARAGRAPH_STYLE}">As-of Date: '
        f"{_escape(outcome.as_of.isoformat())}</p>\n"
        "</header>\n"
        "<main>\n"
        "<h2>Run Summary</h2>\n"
        f"{summary_html}\n"
        "<h2>Stuck Lists</h2>\n"
        f"{links_list_html}\n"
        "<h2>No stuck candidates this week</h2>\n"
        f"{zero_stuck_html}\n"
        f'<h2 style="{GROUP_HEADING_STYLE}">Exceptions</h2>\n'
        f'<p style="{MUTED_PARAGRAPH_STYLE}">Exceptions need review before the '
        "Stuck Lists are sent: each category below names the affected CSV lines "
        "and the plain-English reason. They stay out of Hiring Manager lists.</p>\n"
        "<h2>Dropped Exact Duplicates</h2>\n"
        f"{duplicates_html}\n"
        "<h2>Conflicts</h2>\n"
        f"{conflicts_html}\n"
        "<h2>Exceptions: Missing Hiring Manager</h2>\n"
        f'{_render_exception_table(outcome.missing_hiring_managers, "Missing Hiring Manager Exceptions")}\n'
        "<h2>Exceptions: Missing Status Date</h2>\n"
        f'{_render_exception_table(outcome.missing_status_dates, "Missing Status Date Exceptions")}\n'
        "<h2>Exceptions: Invalid or Ambiguous Status Date</h2>\n"
        f'{_render_exception_table(outcome.invalid_status_dates, "Invalid or Ambiguous Status Date Exceptions")}\n'
        "<h2>Exceptions: Unknown Status</h2>\n"
        f'{_render_exception_table(outcome.unknown_statuses, "Unknown Status Exceptions")}\n'
        "<h2>Exceptions: Malformed Row</h2>\n"
        f"{malformed_html}\n"
        "<h2>Data Notes</h2>\n"
        f'<p style="{MUTED_PARAGRAPH_STYLE}">Non-blocking observations for the '
        "Office Manager. Data Notes never change Status, stuck eligibility, or "
        "who appears on a Stuck List.</p>\n"
        f"{data_notes_html}\n"
        "</main>\n"
        "</div>"
    )
    return _page("Office Manager Index", body_html)
