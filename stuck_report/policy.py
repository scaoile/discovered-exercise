import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .config import PolicyConfig
from .errors import EvaluationError
from .ingest import ExportRow, ParsedExport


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
class ConflictRow:
    line_number: int
    candidate_name: str
    email: str
    job_title: str
    hiring_manager: str
    status: str
    status_date: str
    assessment_score: str


@dataclass(frozen=True)
class ApplicationConflict:
    rows: List[ConflictRow]


@dataclass
class HiringManagerList:
    hiring_manager: str
    applications: List[StuckApplication]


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


def _sort_key(application: StuckApplication):
    days = application.days_stuck
    return (
        days is None,
        -(days if days is not None else 0),
        application.candidate_name.lower(),
        application.job_title.lower(),
    )


def _normalize_identity(value: str) -> str:
    return value.strip().casefold()


def _to_conflict_row(row: ExportRow) -> ConflictRow:
    return ConflictRow(
        line_number=row.line_number,
        candidate_name=row.candidate_name,
        email=row.email,
        job_title=row.job_title,
        hiring_manager=row.hiring_manager,
        status=row.status,
        status_date=row.status_date_raw,
        assessment_score=row.assessment_score,
    )


def evaluate(parsed: ParsedExport, config: PolicyConfig, as_of: dt.date) -> EvaluationOutcome:
    exact_duplicates: List[ExactDuplicateDrop] = []
    seen_raw_rows: Dict[Tuple[str, ...], ExportRow] = {}
    unique_rows: List[ExportRow] = []
    for row in parsed.rows:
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
        application_key = (
            _normalize_identity(row.email),
            _normalize_identity(row.job_title),
        )
        application_groups.setdefault(application_key, []).append(row)

    conflicts: List[ApplicationConflict] = []
    single_application_rows: List[ExportRow] = []
    for group in application_groups.values():
        if len(group) > 1:
            conflicts.append(
                ApplicationConflict(
                    rows=[_to_conflict_row(row) for row in group]
                )
            )
        else:
            single_application_rows.append(group[0])

    stuck: List[StuckApplication] = []
    all_hiring_managers: Dict[str, str] = {}
    stuck_hiring_managers = set()

    for row in single_application_rows:
        hiring_manager_key = row.hiring_manager.strip()
        if not hiring_manager_key:
            raise EvaluationError(
                f"Row at line {row.line_number} has no Hiring Manager"
            )
        all_hiring_managers.setdefault(hiring_manager_key, row.hiring_manager.strip())

        status_key = row.status.strip()
        rule = config.statuses.get(status_key)
        if rule is None:
            raise EvaluationError(
                f"Row at line {row.line_number} has Unknown Status {status_key!r}"
            )
        if rule.stuck == "never":
            continue

        if rule.stuck == "immediate":
            if row.status_date is not None:
                days_stuck: Optional[int] = (as_of - row.status_date).days
            else:
                days_stuck = None
            stuck_reason = f"Immediate follow-up required (status: {status_key})"
            is_stuck = True
        else:
            if row.status_date is None:
                raise EvaluationError(
                    f"Row at line {row.line_number} has no usable Status Date"
                )
            days_stuck = (as_of - row.status_date).days
            if days_stuck > config.stale_days:
                is_stuck = True
                stuck_reason = (
                    f"Stale for {days_stuck} days in status "
                    f"(threshold: {config.stale_days} days)"
                )
            else:
                is_stuck = False

        if not is_stuck:
            continue

        application = StuckApplication(
            candidate_name=row.candidate_name,
            email=row.email,
            job_title=row.job_title,
            hiring_manager=row.hiring_manager,
            status=row.status,
            stuck_reason=stuck_reason,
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
    for hiring_manager_key in sorted(grouped_by_hiring_manager, key=str.lower):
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
        key=str.lower,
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
    )
