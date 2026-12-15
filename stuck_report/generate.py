import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

from .config import PolicyConfig, load_config
from .dates import parse_iso_date
from .errors import ConfigError, ExportError
from .ingest import parse_export
from .policy import EvaluationOutcome, evaluate
from .render import (
    GENERATOR_META,
    build_hiring_manager_filenames,
    render_hiring_manager_page,
    render_index,
)


@dataclass(frozen=True)
class ManagerPage:
    hiring_manager: str
    filename: str
    path: Path


@dataclass(frozen=True)
class GenerationResult:
    as_of: dt.date
    date_dir: Path
    index_path: Path
    manager_pages: List[ManagerPage]
    outcome: EvaluationOutcome
    foreign_files: List[str]


def resolve_as_of(
    as_of_override: Optional[str],
    config_as_of: Optional[dt.date],
    as_of_label: str = "As-of Date",
) -> dt.date:
    if as_of_override is not None:
        try:
            return parse_iso_date(as_of_override.strip())
        except ValueError:
            raise ConfigError(
                f"{as_of_label} must be an ISO date (YYYY-MM-DD), "
                f"got {as_of_override!r}"
            ) from None
    if config_as_of is not None:
        return config_as_of
    return dt.date.today()


def _load_policy(config: Union[Path, PolicyConfig]) -> PolicyConfig:
    if isinstance(config, PolicyConfig):
        return config
    return load_config(Path(config))


def effective_as_of(
    config: Union[Path, PolicyConfig] = Path("config.json"),
    as_of_override: Optional[str] = None,
    *,
    as_of_label: str = "As-of Date",
) -> dt.date:
    policy = _load_policy(config)
    return resolve_as_of(
        as_of_override, policy.as_of_date, as_of_label=as_of_label
    )


def is_tool_created_html(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() != ".html":
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    head_match = re.search(r"<head\b[^>]*>(.*?)</head>", text, re.I | re.S)
    return bool(head_match and GENERATOR_META in head_match.group(1))


def _find_foreign_files(date_dir: Path) -> List[str]:
    if not date_dir.is_dir():
        return []
    return sorted(
        path.name
        for path in date_dir.iterdir()
        if not is_tool_created_html(path)
    )


def _read_export_text(export_source: Union[str, Path]) -> str:
    if isinstance(export_source, str):
        return export_source
    export_path = Path(export_source)
    try:
        return export_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ExportError(f"could not read Export file {export_path}: {exc}") from None


def generate_report(
    export_source: Union[str, Path],
    config: Union[Path, PolicyConfig] = Path("config.json"),
    as_of_override: Optional[str] = None,
    out_dir: Path = Path("output"),
    *,
    as_of_label: str = "As-of Date",
) -> GenerationResult:
    policy = _load_policy(config)
    as_of = resolve_as_of(
        as_of_override, policy.as_of_date, as_of_label=as_of_label
    )
    export_text = _read_export_text(export_source)

    parsed = parse_export(export_text, as_of=as_of)
    outcome = evaluate(parsed, policy, as_of)

    hiring_manager_filenames = build_hiring_manager_filenames(
        outcome.hiring_manager_lists
    )
    date_dir = Path(out_dir) / outcome.as_of.isoformat()
    foreign_files = _find_foreign_files(date_dir)

    hiring_manager_pages: Dict[str, str] = {}
    manager_pages: List[ManagerPage] = []
    for hiring_manager_list in outcome.hiring_manager_lists:
        hiring_manager = hiring_manager_list.hiring_manager
        filename = hiring_manager_filenames[hiring_manager]
        hiring_manager_pages[filename] = render_hiring_manager_page(
            hiring_manager, hiring_manager_list.applications, outcome.as_of
        )
        manager_pages.append(
            ManagerPage(
                hiring_manager=hiring_manager,
                filename=filename,
                path=date_dir / filename,
            )
        )
    index_html = render_index(
        outcome, hiring_manager_filenames, foreign_files=foreign_files
    )

    index_filename = "index.html"
    planned_outputs = dict(hiring_manager_pages)
    planned_outputs[index_filename] = index_html
    for filename in planned_outputs:
        target = date_dir / filename
        if target.exists() and not is_tool_created_html(target):
            raise ExportError(
                f"Output file {target} already exists and was not created by "
                "stuck_report; refusing to overwrite it"
            )

    date_dir.mkdir(parents=True, exist_ok=True)
    for existing in date_dir.iterdir():
        if (
            existing.name not in planned_outputs
            and is_tool_created_html(existing)
        ):
            existing.unlink()

    for filename, page_html in planned_outputs.items():
        (date_dir / filename).write_text(page_html, encoding="utf-8")

    return GenerationResult(
        as_of=outcome.as_of,
        date_dir=date_dir,
        index_path=date_dir / index_filename,
        manager_pages=manager_pages,
        outcome=outcome,
        foreign_files=foreign_files,
    )
