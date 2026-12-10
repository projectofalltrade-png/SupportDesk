from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from typing import Mapping

_APP_ID_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")
_APP_NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]*$")
_UNSAFE_COMPANY_CHARS_RE = re.compile(r'["\\<>&]')


@dataclass(frozen=True)
class BrandingConfig:
    """Validated branding and optional self-hosted server configuration."""

    app_name: str
    app_id: str
    company_name: str
    icon_path: str
    rendezvous_server: str = ""
    rs_pub_key: str = ""


def _require_non_empty_str(raw: Mapping[str, object], key: str) -> str:
    val = raw.get(key)
    if not isinstance(val, str):
        raise ValueError(f"{key} must be a string")
    value = val.strip()
    if not value:
        raise ValueError(f"{key} must be a non-empty string")
    return value


def load_branding_config(
    json_path: Path, env: Mapping[str, str] | None = None
) -> BrandingConfig:
    """Load branding configuration from JSON and apply optional env overrides."""
    raw = json.loads(Path(json_path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("branding config root must be a JSON object")

    app_name = _require_non_empty_str(raw, "app_name")
    if not _APP_NAME_RE.match(app_name):
        raise ValueError(
            "app_name must start with a letter, digit, or underscore and contain only letters, digits, hyphens, or underscores"
        )

    company_name = _require_non_empty_str(raw, "company_name")
    if _UNSAFE_COMPANY_CHARS_RE.search(company_name):
        raise ValueError("company_name must not contain quotes, backslashes, or XML special characters")

    icon_path = _require_non_empty_str(raw, "icon_path")

    app_id = _require_non_empty_str(raw, "app_id")
    if not _APP_ID_RE.match(app_id):
        raise ValueError(
            "app_id must be lowercase reverse-domain with at least 3 segments (e.g. com.supportdesk.app)"
        )

    env_map = os.environ if env is None else env
    rendezvous_server = str(
        env_map.get("RENDEZVOUS_SERVER", "") or raw.get("rendezvous_server", "") or ""
    ).strip()
    rs_pub_key = str(
        env_map.get("RS_PUB_KEY", "") or raw.get("rs_pub_key", "") or ""
    ).strip()

    return BrandingConfig(
        app_name=app_name,
        app_id=app_id,
        company_name=company_name,
        icon_path=icon_path,
        rendezvous_server=rendezvous_server,
        rs_pub_key=rs_pub_key,
    )
