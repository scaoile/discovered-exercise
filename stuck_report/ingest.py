import csv
import datetime as dt
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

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
    raw_fields: Tuple[str, ...]
    extra_values: Tuple[str, ...]


@dataclass(frozen=True)
class MalformedRow:
    line_number: int
    reason: str
    raw_fields: Tuple[str, ...] = ()


@dataclass
class ParsedExport:
    rows: List[ExportRow]
    extra_columns: List[str] = field(default_factory=list)
    malformed_rows: List[MalformedRow] = field(default_factory=list)


def _trim_header(value: str) -> str:
    previous = None
    trimmed = value
    while trimmed != previous:
        previous = trimmed
        trimmed = trimmed.strip().strip("\ufeff")
    return trimmed


def _normalize_header(value: str) -> str:
    return _trim_header(value).lower()


def parse_export(text: str, as_of: Optional[dt.date] = None) -> ParsedExport:
    if not text.strip():
        raise ExportError("Export is empty: no CSV header row was found")

    stream = io.StringIO(text)
    reader = csv.reader(stream, strict=True)
    try:
        header = next(reader)
    except StopIteration:
        raise ExportError("Export is empty: no CSV header row was found") from None
    except csv.Error as exc:
        raise ExportError(f"Export header is not valid CSV: {exc}") from None

    if not any(cell.strip() for cell in header):
        raise ExportError("Export has no CSV header row")

    normalized_positions: Dict[str, List[int]] = {}
    for index, cell in enumerate(header):
        normalized_positions.setdefault(_normalize_header(cell), []).append(index)

    missing = [
        name for name in REQUIRED_HEADERS if _normalize_header(name) not in normalized_positions
    ]
    duplicated = [
        name
        for name in REQUIRED_HEADERS
        if len(normalized_positions.get(_normalize_header(name), [])) > 1
    ]
    header_problems = []
    if missing:
        header_problems.append(
            f"Export is missing required header(s): {', '.join(missing)}"
        )
    if duplicated:
        header_problems.append(
            f"Export has duplicate required header(s): {', '.join(duplicated)}"
        )
    if header_problems:
        raise ExportError("; ".join(header_problems))

    required_positions = {
        name: normalized_positions[_normalize_header(name)][0] for name in REQUIRED_HEADERS
    }
    required_normalized = {_normalize_header(name) for name in REQUIRED_HEADERS}
    extra_columns: List[str] = []
    extra_column_positions: List[int] = []
    seen_extra_columns = set()
    for index, cell in enumerate(header):
        normalized_cell = _normalize_header(cell)
        trimmed_cell = _trim_header(cell)
        if (
            not normalized_cell
            or normalized_cell in required_normalized
            or trimmed_cell in seen_extra_columns
        ):
            continue
        seen_extra_columns.add(trimmed_cell)
        extra_columns.append(trimmed_cell)
        extra_column_positions.append(index)

    rows: List[ExportRow] = []
    malformed_rows: List[MalformedRow] = []
    base_line = 0
    line_starts: Optional[List[int]] = None
    while True:
        line_number = base_line + reader.line_num + 1
        try:
            raw_row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            malformed_rows.append(
                MalformedRow(
                    line_number=line_number,
                    reason=f"unparseable CSV structure: {exc}",
                )
            )
            if line_starts is None:
                line_starts = []
                offset = 0
                for physical_line in text.splitlines(keepends=True):
                    line_starts.append(offset)
                    offset += len(physical_line)
            if str(exc) == "unexpected end of data":
                next_line = line_number + 1
            else:
                next_line = base_line + reader.line_num + 1
            if next_line > len(line_starts):
                break
            stream.seek(line_starts[next_line - 1])
            reader = csv.reader(stream, strict=True)
            base_line = next_line - 1
            continue
        if not raw_row:
            continue
        if len(raw_row) != len(header):
            malformed_rows.append(
                MalformedRow(
                    line_number=line_number,
                    reason=(
                        f"expected {len(header)} fields, found {len(raw_row)}"
                    ),
                    raw_fields=tuple(raw_row),
                )
            )
            continue

        status_date_raw = raw_row[required_positions["Status Date"]]
        status_date = None
        status_date_error = None
        if status_date_raw.strip():
            try:
                status_date = parse_status_date(status_date_raw, as_of=as_of)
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
                raw_fields=tuple(raw_row),
                extra_values=tuple(
                    raw_row[position] for position in extra_column_positions
                ),
            )
        )

    return ParsedExport(
        rows=rows,
        extra_columns=extra_columns,
        malformed_rows=malformed_rows,
    )
