import csv
import datetime as dt
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .dates import parse_status_date
from .errors import ExportError


REQUIRED_HEADERS = [
    "Candidate Name",
    "Email",
    "Job Title",
    "Hiring Manager",
    "Status",
    "Status Date",
    "Assessment Score",
]


@dataclass(frozen=True)
class ExportRow:
    line_number: int
    candidate_name: str
    email: str
    job_title: str
    hiring_manager: str
    status: str
    status_date_raw: str
    status_date: Optional[dt.date]
    status_date_error: Optional[str]
    assessment_score: str


@dataclass
class ParsedExport:
    rows: List[ExportRow]
    extra_columns: List[str] = field(default_factory=list)


def _normalize_header(value: str) -> str:
    return value.lstrip("\ufeff").strip().lower()


def parse_export(text: str) -> ParsedExport:
    if not text.strip():
        raise ExportError("Export is empty: no CSV header row was found")

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        raise ExportError("Export is empty: no CSV header row was found") from None

    if not any(cell.strip() for cell in header):
        raise ExportError("Export has no CSV header row")

    normalized_positions: Dict[str, List[int]] = {}
    for index, cell in enumerate(header):
        normalized_positions.setdefault(_normalize_header(cell), []).append(index)

    missing = [
        name for name in REQUIRED_HEADERS if _normalize_header(name) not in normalized_positions
    ]
    if missing:
        raise ExportError(f"Export is missing required header(s): {', '.join(missing)}")

    duplicated = [
        name
        for name in REQUIRED_HEADERS
        if len(normalized_positions[_normalize_header(name)]) > 1
    ]
    if duplicated:
        raise ExportError(f"Export has duplicate required header(s): {', '.join(duplicated)}")

    required_positions = {
        name: normalized_positions[_normalize_header(name)][0] for name in REQUIRED_HEADERS
    }
    required_normalized = {_normalize_header(name) for name in REQUIRED_HEADERS}
    extra_columns = [
        cell.strip()
        for index, cell in enumerate(header)
        if _normalize_header(cell) not in required_normalized and cell.strip()
    ]

    rows: List[ExportRow] = []
    for raw_row in reader:
        line_number = reader.line_num
        if not raw_row:
            continue
        if len(raw_row) != len(header):
            raise ExportError(
                f"Malformed CSV row at line {line_number}: expected {len(header)} fields, "
                f"found {len(raw_row)}"
            )

        status_date_raw = raw_row[required_positions["Status Date"]]
        status_date = None
        status_date_error = None
        if status_date_raw.strip():
            try:
                status_date = parse_status_date(status_date_raw)
            except ValueError as exc:
                status_date_error = str(exc)

        rows.append(
            ExportRow(
                line_number=line_number,
                candidate_name=raw_row[required_positions["Candidate Name"]],
                email=raw_row[required_positions["Email"]],
                job_title=raw_row[required_positions["Job Title"]],
                hiring_manager=raw_row[required_positions["Hiring Manager"]],
                status=raw_row[required_positions["Status"]],
                status_date_raw=status_date_raw,
                status_date=status_date,
                status_date_error=status_date_error,
                assessment_score=raw_row[required_positions["Assessment Score"]],
            )
        )

    return ParsedExport(rows=rows, extra_columns=extra_columns)
