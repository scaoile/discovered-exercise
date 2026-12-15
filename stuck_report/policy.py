import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .config import PolicyConfig
from .ingest import ExportRow, MalformedRow, ParsedExport


@dataclass(frozen=True)
class StuckApplication:
    candidate_name: str
    email: str
    job_title: str
    hiring_manager: str
    status: str
    stuck_reason: str
    days_stuck: Optional[int]
    suggested_next_action: str
    assessment_score: str


@dataclass(frozen=True)
class ExactDuplicateDrop:
    line_number: int
    original_line_number: int
    candidate_name: str
    email: str
    job_title: str


@dataclass(frozen=True)
class ApplicationConflict:
    rows: List[ExportRow]


@dataclass
class HiringManagerList:
    hiring_manager: str
    applications: List[StuckApplication]


@dataclass(frozen=True)
class ApplicationException:
    line_number: int
    candidate_name: str
    email: str
    job_title: str
    hiring_manager: str
    status: str
    status_date_raw: str
    reason: str


@dataclass(frozen=True)
class DataNote:
    line_number: int
    candidate_name: str
    email: str
    job_title: str
    hiring_manager: str
    status: str
    assessment_score: str
    message: str


@dataclass
class EvaluationOutcome:
    as_of: dt.date
    rows_read: int
    stuck_applications: List[StuckApplication] = field(default_factory=list)
    hiring_manager_lists: List[HiringManagerList] = field(default_factory=list)
    zero_stuck_hiring_managers: List[str] = field(default_factory=list)
    ignored_extra_columns: List[str] = field(default_factory=list)
    exact_duplicates: List[ExactDuplicateDrop] = field(default_factory=list)
    conflicts: List[ApplicationConflict] = field(default_factory=list)
    data_notes: List[DataNote] = field(default_factory=list)
    malformed_rows: List[MalformedRow] = field(default_factory=list)
    missing_hiring_managers: List[ApplicationException] = field(default_factory=list)
    missing_status_dates: List[ApplicationException] = field(default_factory=list)
    invalid_status_dates: List[ApplicationException] = field(default_factory=list)
    unknown_statuses: List[ApplicationException] = field(default_factory=list)
    foreign_files: List[str] = field(default_factory=list)


def _sort_key(application: StuckApplication):
    days = application.days_stuck
    return (
        days is None,
        -(days if days is not None else 0),
        application.candidate_name.casefold(),
        application.job_title.casefold(),
    )


def _status_score_note(row, status_key: str) -> Optional[DataNote]:
    score = row.assessment_score.strip()
    if status_key == "Assessment Completed" and not score:
        message = (
            "Status/score mismatch: Status 'Assessment Completed' has a blank "
            "Assessment Score"
        )
    elif status_key in {"New candidate", "Send Assessment"} and score:
        message = (
            f"Status/score mismatch: Status '{status_key}' has an Assessment "
            f"Score of {score}"
        )
    else:
        return None
    return DataNote(
        line_number=row.line_number,
        candidate_name=row.candidate_name,
        email=row.email,
        job_title=row.job_title,
        hiring_manager=row.hiring_manager,
        status=row.status,
        assessment_score=row.assessment_score,
        message=message,
    )


def _stale_reason(days_stuck: int, stale_days: int) -> str:
    return f"Stale for {days_stuck} days in status (threshold: {stale_days} days)"


def _application_exception(row: ExportRow, reason: str) -> ApplicationException:
    return ApplicationException(
        line_number=row.line_number,
        candidate_name=row.candidate_name,
        email=row.email,
        job_title=row.job_title,
        hiring_manager=row.hiring_manager,
        status=row.status,
        status_date_raw=row.status_date_raw,
        reason=reason,
    )


def _missing_status_date_reason(rule) -> str:
    if rule is None:
        return (
            "Status Date is missing; the Application cannot be evaluated for "
            "stuckness"
        )
    if rule.stuck == "immediate":
        return (
            "Status Date is missing; this immediate-stuck Status still appears on "
            "the Hiring Manager's Stuck List with days marked unknown"
        )
    if rule.stuck == "stale":
        return (
            "Status Date is missing; cannot determine whether the stale threshold "
            "was exceeded, so the Application is only reported in Exceptions"
        )
    return (
        "Status Date is missing; the Status is never stuck, but the missing "
        "Status Date is reported for review"
    )


def _normalize_identity(value: str) -> str:
    return value.strip().casefold()


def _application_key(row: ExportRow) -> Tuple[str, str]:
    return (_normalize_identity(row.email), _normalize_identity(row.job_title))


def _dedupe_and_partition(rows: List[ExportRow]):
    exact_duplicates: List[ExactDuplicateDrop] = []
    seen_raw_rows: Dict[Tuple[str, ...], ExportRow] = {}
    unique_rows: List[ExportRow] = []
    for row in rows:
        original = seen_raw_rows.get(row.raw_fields)
        if original is not None:
            exact_duplicates.append(
                ExactDuplicateDrop(
                    line_number=row.line_number,
                    original_line_number=original.line_number,
                    candidate_name=original.candidate_name,
                    email=original.email,
                    job_title=original.job_title,
                )
            )
            continue
        seen_raw_rows[row.raw_fields] = row
        unique_rows.append(row)

    application_groups: Dict[Tuple[str, str], List[ExportRow]] = {}
    for row in unique_rows:
        application_groups.setdefault(_application_key(row), []).append(row)

    conflicts: List[ApplicationConflict] = []
    single_application_rows: List[ExportRow] = []
    for group in application_groups.values():
        if len(group) > 1:
            conflicts.append(ApplicationConflict(rows=list(group)))
        else:
            single_application_rows.append(group[0])

    return exact_duplicates, unique_rows, conflicts, single_application_rows


def evaluate(parsed: ParsedExport, config: PolicyConfig, as_of: dt.date) -> EvaluationOutcome:
    exact_duplicates, unique_rows, conflicts, single_application_rows = (
        _dedupe_and_partition(parsed.rows)
    )

    stuck: List[StuckApplication] = []
    data_notes: List[DataNote] = []
    missing_hiring_managers: List[ApplicationException] = []
    missing_status_dates: List[ApplicationException] = []
    invalid_status_dates: List[ApplicationException] = []
    unknown_statuses: List[ApplicationException] = []
    all_hiring_managers: Dict[str, str] = {}
    for row in single_application_rows:
        hiring_manager_key = row.hiring_manager.strip()
        if hiring_manager_key:
            all_hiring_managers.setdefault(hiring_manager_key, hiring_manager_key)
    stuck_hiring_managers = set()

    for row in single_application_rows:
        hiring_manager_key = row.hiring_manager.strip()
        status_key = row.status.strip()
        rule = config.statuses.get(status_key)
        has_missing_status_date = not row.status_date_raw.strip()
        has_invalid_status_date = (
            row.status_date is None and row.status_date_error is not None
        )

        if not hiring_manager_key:
            missing_hiring_managers.append(
                _application_exception(
                    row,
                    "Hiring Manager is blank; the Application cannot be assigned "
                    "and is not inferred from Job Title",
                )
            )

        if rule is None:
            unknown_statuses.append(
                _application_exception(
                    row,
                    f"Unknown Status {status_key!r} is not configured; the "
                    "Application is not guessed into a stuck category",
                )
            )
        else:
            note = _status_score_note(row, status_key)
            if note is not None:
                data_notes.append(note)

        if has_missing_status_date:
            missing_status_dates.append(
                _application_exception(row, _missing_status_date_reason(rule))
            )
        elif has_invalid_status_date:
            invalid_status_dates.append(
                _application_exception(
                    row,
                    f"Invalid or ambiguous Status Date {row.status_date_raw!r}: "
                    f"{row.status_date_error}",
                )
            )

        if not hiring_manager_key or rule is None:
            continue

        if rule.stuck == "never":
            continue

        days_stuck: Optional[int] = None
        if row.status_date is not None:
            days_stuck = (as_of - row.status_date).days

        reasons: List[str] = []
        if rule.stuck == "immediate":
            is_stuck = True
            reasons.append(f"Immediate follow-up required (status: {status_key})")
            if days_stuck is not None and days_stuck > config.stale_days:
                reasons.append(_stale_reason(days_stuck, config.stale_days))
        else:
            if days_stuck is None:
                continue
            is_stuck = days_stuck > config.stale_days
            if is_stuck:
                reasons.append(_stale_reason(days_stuck, config.stale_days))

        if not is_stuck:
            continue

        application = StuckApplication(
            candidate_name=row.candidate_name,
            email=row.email,
            job_title=row.job_title,
            hiring_manager=row.hiring_manager,
            status=row.status,
            stuck_reason="; ".join(reasons),
            days_stuck=days_stuck,
            suggested_next_action=rule.action or "",
            assessment_score=row.assessment_score,
        )
        stuck.append(application)
        stuck_hiring_managers.add(hiring_manager_key)

    grouped_by_hiring_manager: Dict[str, List[StuckApplication]] = {}
    for application in stuck:
        hiring_manager_key = application.hiring_manager.strip()
        grouped_by_hiring_manager.setdefault(hiring_manager_key, []).append(application)

    hiring_manager_lists: List[HiringManagerList] = []
    for hiring_manager_key in sorted(grouped_by_hiring_manager, key=str.casefold):
        applications = sorted(
            grouped_by_hiring_manager[hiring_manager_key], key=_sort_key
        )
        hiring_manager_lists.append(
            HiringManagerList(
                hiring_manager=all_hiring_managers[hiring_manager_key],
                applications=applications,
            )
        )

    zero_stuck_hiring_managers = sorted(
        (
            all_hiring_managers[key]
            for key in all_hiring_managers
            if key not in stuck_hiring_managers
        ),
        key=str.casefold,
    )

    return EvaluationOutcome(
        as_of=as_of,
        rows_read=len(parsed.rows),
        stuck_applications=stuck,
        hiring_manager_lists=hiring_manager_lists,
        zero_stuck_hiring_managers=zero_stuck_hiring_managers,
        ignored_extra_columns=list(parsed.extra_columns),
        exact_duplicates=exact_duplicates,
        conflicts=conflicts,
        data_notes=data_notes,
        malformed_rows=list(parsed.malformed_rows),
        missing_hiring_managers=missing_hiring_managers,
        missing_status_dates=missing_status_dates,
        invalid_status_dates=invalid_status_dates,
        unknown_statuses=unknown_statuses,
    )
