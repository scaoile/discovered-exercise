import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from .errors import ExportError, StuckReportError
from .generate import generate_report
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


def run(args) -> int:
    export_path = Path(args.export)
    try:
        export_text = export_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ExportError(f"could not read Export file {export_path}: {exc}") from None

    result = generate_report(
        export_text,
        config=Path(args.config),
        as_of_override=args.as_of,
        out_dir=Path(args.out),
    )

    print(
        f"Processed {result.outcome.rows_read} rows: "
        f"{len(result.outcome.stuck_applications)} Stuck Applications across "
        f"{len(result.outcome.hiring_manager_lists)} Hiring Managers."
    )
    print(
        f"Wrote {len(result.manager_pages)} Hiring Manager page(s) "
        f"and index: {result.index_path}"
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
