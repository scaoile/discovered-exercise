import datetime as dt
import html
import re
import unicodedata
from typing import Dict, List, Optional

from .policy import ApplicationException, EvaluationOutcome, StuckApplication
from .ui import (
    BERRY,
    BODY_STYLE,
    CAPTION_STYLE,
    CELL_STYLE,
    COPY_BUTTON_STYLE,
    COPY_HINT_STYLE,
    COPY_STATUS_STYLE,
    DAYS_CELL_STYLE,
    DAYS_HEADER_STYLE,
    GROUP_HEADING_STYLE,
    H1_STYLE,
    HEADER_CELL_STYLE,
    HEADER_STRIP_STYLE,
    MUTED_PARAGRAPH_STYLE,
    PAGE_SHELL_STYLE,
    PARAGRAPH_STYLE,
    ROW_ALT,
    TABLE_SCROLL_STYLE,
    TABLE_STYLE,
    WHITE,
    BERRY_PALE,
    TEAL,
    embedded_css,
    render_summary_table,
    utility_row_html,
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

_TABLE_TONES = {
    "exception": (
        f" border-left: 4px solid {BERRY};",
        f"{HEADER_CELL_STYLE} background-color: {BERRY_PALE};",
    ),
    "note": (
        f" border-left: 4px solid {TEAL};",
        HEADER_CELL_STYLE,
    ),
}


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


COPY_SCRIPT = """(function () {
  var button = document.getElementById("copy-stuck-list");
  var status = document.getElementById("copy-status");
  var table = document.querySelector("table.work-order");
  if (!button || !status || !table) {
    return;
  }
  function setStatus(message) {
    status.textContent = message;
  }
  function fallbackCopy() {
    var selection = window.getSelection();
    if (!selection) {
      setStatus("Copy failed. Select the table and copy it.");
      return;
    }
    var range = document.createRange();
    range.selectNode(table);
    selection.removeAllRanges();
    selection.addRange(range);
    var copied = false;
    try {
      copied = document.execCommand("copy");
    } catch (error) {
      copied = false;
    }
    selection.removeAllRanges();
    setStatus(copied ? "Copied the Stuck List table." : "Copy failed. Select the table and copy it.");
  }
  button.addEventListener("click", function () {
    var html = table.outerHTML;
    var text = table.innerText || table.textContent || "";
    if (navigator.clipboard && window.ClipboardItem) {
      var item = new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([text], { type: "text/plain" })
      });
      navigator.clipboard.write([item]).then(function () {
        setStatus("Copied the Stuck List table.");
      }).catch(fallbackCopy);
      return;
    }
    fallbackCopy();
  });
})();"""


def _page(
    title: str,
    body_html: str,
    include_print: bool = True,
    include_copy_script: bool = False,
) -> str:
    script_html = (
        f"<script>\n{COPY_SCRIPT}\n</script>\n" if include_copy_script else ""
    )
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
        f"{script_html}"
        "</body>\n"
        "</html>\n"
    )


def _render_items_or_none(items_html: str) -> str:
    return f"<ul>{items_html}</ul>" if items_html else "<p>None</p>"


def _render_scroller(
    region_label: str, inner_html: str, focusable: bool = True
) -> str:
    if focusable:
        attributes = (
            f'class="table-scroll" role="region" '
            f'aria-label="{_escape(region_label)}" tabindex="0" '
        )
    else:
        attributes = 'class="table-scroll" '
    return (
        f"<div {attributes}style=\"{TABLE_SCROLL_STYLE}\">\n"
        f"{inner_html}\n"
        "</div>"
    )


def _render_table(
    headers: List[str],
    rows: List[List[object]],
    caption: Optional[str] = None,
    tone: Optional[str] = None,
    table_class: str = "data-table",
    column_header_styles: Optional[Dict[int, str]] = None,
    column_cell_styles: Optional[Dict[int, str]] = None,
    region_label: Optional[str] = None,
) -> str:
    table_style = TABLE_STYLE
    header_style = HEADER_CELL_STYLE
    if tone is not None:
        tone_style, tone_header_style = _TABLE_TONES[tone]
        table_style += tone_style
        header_style = tone_header_style
    header_cells = "".join(
        f'<th scope="col" '
        f'style="{(column_header_styles or {}).get(index, header_style)}">'
        f"{_escape(column)}</th>"
        for index, column in enumerate(headers)
    )
    body_rows = []
    for row_index, row in enumerate(rows):
        row_background = ROW_ALT if row_index % 2 else WHITE
        cell_style = f"{CELL_STYLE} background-color: {row_background};"
        cells = "".join(
            f'<td style="{(column_cell_styles or {}).get(index, cell_style)}">'
            f"{_escape(cell)}</td>"
            for index, cell in enumerate(row)
        )
        body_rows.append(f"<tr>{cells}</tr>")
    caption_html = (
        f'<caption style="{CAPTION_STYLE}">{_escape(caption)}</caption>\n'
        if caption
        else ""
    )
    class_attribute = f' class="{table_class}"' if table_class else ""
    inner = (
        f'<table{class_attribute} style="{table_style}">\n'
        f"{caption_html}"
        f"<thead><tr>{header_cells}</tr></thead>\n"
        f"<tbody>{''.join(body_rows)}</tbody>\n"
        "</table>"
    )
    return _render_scroller(
        region_label or caption or "Data table", inner, focusable=True
    )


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
    rows = []
    for application in applications:
        days = "unknown" if application.days_stuck is None else str(application.days_stuck)
        rows.append(
            [
                application.candidate_name,
                application.email,
                application.job_title,
                application.status,
                application.stuck_reason,
                days,
                application.suggested_next_action,
                application.assessment_score.strip(),
            ]
        )

    table_region = _render_table(
        COLUMNS,
        rows,
        caption=(
            f"Stuck Applications for {hiring_manager}, ordered longest stuck "
            "first; applications with unknown days appear last."
        ),
        table_class="work-order",
        column_header_styles={5: DAYS_HEADER_STYLE},
        column_cell_styles={5: DAYS_CELL_STYLE},
        region_label=f"Stuck Applications for {hiring_manager}",
    )

    body_html = (
        f'<div class="page-shell" style="{PAGE_SHELL_STYLE}">\n'
        f'<header class="site-header" style="{HEADER_STRIP_STYLE}">\n'
        f'{utility_row_html(as_of.isoformat(), "As-of Date", privacy_class="no-print")}\n'
        f'<h1 style="{H1_STYLE}">Stuck List: {_escape(hiring_manager)}</h1>\n'
        f'<p class="no-print" style="{COPY_HINT_STYLE}">'
        "Longest stuck first; applications with unknown days appear last. "
        "Use Copy Stuck List to copy the table with its inline styling into "
        "Gmail or Outlook.</p>\n"
        f'<p class="no-print" style="margin: 12px 0 0;">'
        f'<button type="button" id="copy-stuck-list" class="copy-button" '
        f'style="{COPY_BUTTON_STYLE}">Copy Stuck List</button>'
        f' <span id="copy-status" role="status" aria-live="polite" '
        f'style="{COPY_STATUS_STYLE}"></span></p>\n'
        "</header>\n"
        "<main>\n"
        f"{table_region}\n"
        "</main>\n"
        "</div>"
    )
    return _page(
        f"Stuck List - {hiring_manager}", body_html, include_copy_script=True
    )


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
    summary_html = render_summary_table(
        summary_rows,
        f"Run Summary for As-of Date {outcome.as_of.isoformat()}",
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
        f'{utility_row_html(outcome.as_of.isoformat(), "As-of Date")}\n'
        f'<h1 style="{H1_STYLE}">Office Manager Index</h1>\n'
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
    return _page("Office Manager Index", body_html, include_print=False)
