import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union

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
    as_of_override: Optional[str], config_as_of: Optional[dt.date]
) -> dt.date:
    if as_of_override is not None:
        try:
            return parse_iso_date(as_of_override.strip())
        except ValueError:
            raise ConfigError(
                f"--as-of must be an ISO date (YYYY-MM-DD), got {as_of_override!r}"
            ) from None
    if config_as_of is not None:
        return config_as_of
    return dt.date.today()


def _load_policy(config: Union[Path, PolicyConfig]) -> PolicyConfig:
    if isinstance(config, PolicyConfig):
        return config
    return load_config(Path(config))


def _is_tool_created_html(path: Path) -> bool:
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
        if not _is_tool_created_html(path)
    )


def generate_report(
    export_text: str,
    config: Union[Path, PolicyConfig] = Path("config.json"),
    as_of_override: Optional[str] = None,
    out_dir: Path = Path("output"),
) -> GenerationResult:
    policy = _load_policy(config)
    as_of = resolve_as_of(as_of_override, policy.as_of_date)

    parsed = parse_export(export_text, as_of=as_of)
    outcome = evaluate(parsed, policy, as_of)

    hiring_manager_filenames = build_hiring_manager_filenames(
        outcome.hiring_manager_lists
    )
    date_dir = Path(out_dir) / outcome.as_of.isoformat()
    foreign_files = _find_foreign_files(date_dir)

    hiring_manager_pages = {
        hiring_manager_filenames[hiring_manager_list.hiring_manager]: render_hiring_manager_page(
            hiring_manager_list.hiring_manager,
            hiring_manager_list.applications,
            outcome.as_of,
        )
        for hiring_manager_list in outcome.hiring_manager_lists
    }
    index_html = render_index(
        outcome, hiring_manager_filenames, foreign_files=foreign_files
    )

    planned_outputs = dict(hiring_manager_pages)
    planned_outputs["index.html"] = index_html
    for filename in planned_outputs:
        target = date_dir / filename
        if target.exists() and not _is_tool_created_html(target):
            raise ExportError(
                f"Output file {target} already exists and was not created by "
                "stuck_report; refusing to overwrite it"
            )

    date_dir.mkdir(parents=True, exist_ok=True)
    for existing in date_dir.iterdir():
        if (
            existing.name not in planned_outputs
            and _is_tool_created_html(existing)
        ):
            existing.unlink()

    for filename, page_html in planned_outputs.items():
        (date_dir / filename).write_text(page_html, encoding="utf-8")

    manager_pages = [
        ManagerPage(
            hiring_manager=hiring_manager_list.hiring_manager,
            filename=hiring_manager_filenames[hiring_manager_list.hiring_manager],
            path=date_dir / hiring_manager_filenames[hiring_manager_list.hiring_manager],
        )
        for hiring_manager_list in outcome.hiring_manager_lists
    ]
    return GenerationResult(
        as_of=outcome.as_of,
        date_dir=date_dir,
        index_path=date_dir / "index.html",
        manager_pages=manager_pages,
        outcome=outcome,
        foreign_files=foreign_files,
    )
