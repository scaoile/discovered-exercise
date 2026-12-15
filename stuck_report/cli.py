import argparse
import datetime as dt
import re
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from .config import load_config
from .dates import parse_iso_date
from .errors import ConfigError, ExportError, StuckReportError
from .ingest import parse_export
from .policy import evaluate
from .render import (
    GENERATOR_META,
    build_hiring_manager_filenames,
    render_hiring_manager_page,
    render_index,
)
from .runtime import check_python_version


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stuck_report",
        description="Build weekly HTML Stuck Lists from a Discovered Export.",
    )
    parser.add_argument("export", help="Path to the weekly Export CSV")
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
        "--as-of",
        default=None,
        help="As-of Date in YYYY-MM-DD format (overrides config)",
    )
    return parser


def _resolve_as_of(cli_value: Optional[str], config_value: Optional[dt.date]) -> dt.date:
    if cli_value is not None:
        try:
            return parse_iso_date(cli_value.strip())
        except ValueError:
            raise ConfigError(
                f"--as-of must be an ISO date (YYYY-MM-DD), got {cli_value!r}"
            ) from None
    if config_value is not None:
        return config_value
    return dt.date.today()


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


def run(args) -> int:
    config = load_config(Path(args.config))
    as_of = _resolve_as_of(args.as_of, config.as_of_date)

    export_path = Path(args.export)
    try:
        export_text = export_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ExportError(f"could not read Export file {export_path}: {exc}") from None

    parsed = parse_export(export_text, as_of=as_of)
    outcome = evaluate(parsed, config, as_of)

    hiring_manager_filenames = build_hiring_manager_filenames(
        outcome.hiring_manager_lists
    )
    date_dir = Path(args.out) / outcome.as_of.isoformat()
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
    index_path = date_dir / "index.html"

    print(
        f"Processed {outcome.rows_read} rows: "
        f"{len(outcome.stuck_applications)} Stuck Applications across "
        f"{len(outcome.hiring_manager_lists)} Hiring Managers."
    )
    print(
        f"Wrote {len(hiring_manager_pages)} Hiring Manager page(s) "
        f"and index: {index_path}"
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    if not check_python_version():
        return 1
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except StuckReportError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
