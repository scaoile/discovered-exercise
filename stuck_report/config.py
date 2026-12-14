import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from .dates import parse_iso_date
from .errors import ConfigError


ALLOWED_STUCK_KINDS = {"immediate", "stale", "never"}


@dataclass(frozen=True)
class StatusRule:
    stuck: str
    action: Optional[str]


@dataclass(frozen=True)
class PolicyConfig:
    stale_days: int
    as_of_date: Optional[dt.date]
    statuses: Dict[str, StatusRule]


def _require_string(value, field_name):
    if not isinstance(value, str):
        raise ConfigError(f"{field_name} must be a string, got {value!r}")
    return value


def load_config(path: Path) -> PolicyConfig:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"could not read config file {path}: {exc}") from None

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"config file {path} is not valid JSON at line {exc.lineno} "
            f"column {exc.colno}: {exc.msg}"
        ) from None

    if not isinstance(raw, dict):
        raise ConfigError(
            f"config must be a JSON object, got {type(raw).__name__}"
        )

    allowed_keys = {"stale_days", "as_of_date", "statuses"}
    unknown_keys = sorted(set(raw) - allowed_keys)
    if unknown_keys:
        raise ConfigError(f"unknown config key(s): {', '.join(unknown_keys)}")

    if "stale_days" not in raw:
        raise ConfigError("config is missing required key: stale_days")
    stale_days = raw["stale_days"]
    if isinstance(stale_days, bool) or not isinstance(stale_days, int) or stale_days < 0:
        raise ConfigError(
            "config key stale_days must be a non-negative integer, "
            f"got {stale_days!r}"
        )

    as_of_raw = raw.get("as_of_date")
    as_of_date = None
    if as_of_raw is not None:
        as_of_text = _require_string(as_of_raw, "config key as_of_date")
        try:
            as_of_date = parse_iso_date(as_of_text)
        except ValueError:
            raise ConfigError(
                "config key as_of_date must be an ISO date (YYYY-MM-DD), "
                f"got {as_of_raw!r}"
            ) from None

    if "statuses" not in raw:
        raise ConfigError("config is missing required key: statuses")
    statuses_raw = raw["statuses"]
    if not isinstance(statuses_raw, dict):
        raise ConfigError(
            f"config key statuses must be an object, got {statuses_raw!r}"
        )

    statuses: Dict[str, StatusRule] = {}
    for status_name, rule_raw in statuses_raw.items():
        if not isinstance(status_name, str) or not status_name.strip():
            raise ConfigError(
                f"status names must be non-empty strings, got {status_name!r}"
            )
        if not isinstance(rule_raw, dict):
            raise ConfigError(
                f"status rule for {status_name!r} must be an object, "
                f"got {rule_raw!r}"
            )
        unknown_rule_keys = sorted(set(rule_raw) - {"stuck", "action"})
        if unknown_rule_keys:
            raise ConfigError(
                f"unknown key(s) in status rule for {status_name!r}: "
                + ", ".join(unknown_rule_keys)
            )
        if "stuck" not in rule_raw:
            raise ConfigError(f"status rule for {status_name!r} is missing key: stuck")
        stuck_kind = rule_raw["stuck"]
        if not isinstance(stuck_kind, str):
            raise ConfigError(
                f"status rule for {status_name!r} has invalid stuck value "
                f"{stuck_kind!r}: must be a string"
            )
        if stuck_kind not in ALLOWED_STUCK_KINDS:
            raise ConfigError(
                f"status rule for {status_name!r} has unsupported stuck value "
                f"{stuck_kind!r}; expected 'immediate', 'stale', or 'never'"
            )

        action = rule_raw.get("action")
        if action is not None:
            action = _require_string(action, f"action for status {status_name!r}")
            if not action.strip():
                action = None

        if stuck_kind in {"immediate", "stale"} and action is None:
            raise ConfigError(
                f"status {status_name!r} is {stuck_kind} and requires a non-empty action"
            )
        if stuck_kind == "never" and action is not None:
            raise ConfigError(
                f"status {status_name!r} is never stuck and must have no action, "
                f"got {action!r}"
            )

        statuses[status_name] = StatusRule(stuck=stuck_kind, action=action)

    return PolicyConfig(stale_days=stale_days, as_of_date=as_of_date, statuses=statuses)
