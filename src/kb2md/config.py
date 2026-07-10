"""Persistent configuration for kb2md."""

import json
import logging
import stat
from pathlib import Path
from typing import Any

from kb2md.utils import normalize_url

CONFIG_DIR = Path.home() / ".kb2md"
CONFIG_FILE = CONFIG_DIR / "config.json"

logger = logging.getLogger(__name__)


def _load_config() -> dict[str, Any]:
    """Load the config file, returning an empty dict if it is missing or invalid."""
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed to read config file %s: %s", CONFIG_FILE, exc)
        return {}


def _save_config(data: dict[str, Any]) -> None:
    """Save ``data`` to the config file with restrictive permissions."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        # Restrict read/write to owner only; config may contain a token.
        CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError as exc:
        logger.error("Failed to write config file %s: %s", CONFIG_FILE, exc)
        raise RuntimeError(f"Could not save configuration to {CONFIG_FILE}: {exc}") from exc


def get_default_url() -> str | None:
    """Return the configured default Confluence URL, or None."""
    url = _load_config().get("default_url")
    return normalize_url(url) if url else None


def set_default_url(url: str) -> None:
    """Save ``url`` as the default Confluence URL."""
    data = _load_config()
    data["default_url"] = normalize_url(url)
    _save_config(data)


def get_default_token() -> str | None:
    """Return the configured default Confluence token, or None."""
    token = _load_config().get("default_token")
    return token if token else None


def set_default_token(token: str) -> None:
    """Save ``token`` as the default Confluence token."""
    data = _load_config()
    data["default_token"] = token
    _save_config(data)


def resolve_url(cli_url: str | None, env_url: str | None) -> str:
    """Resolve the effective Confluence URL from CLI, env, or config."""
    if cli_url:
        return normalize_url(cli_url)
    if env_url:
        return normalize_url(env_url)
    config_url = get_default_url()
    if config_url:
        return config_url
    raise ValueError("No Confluence URL provided")


def resolve_token(cli_token: str | None, env_token: str | None) -> str | None:
    """Resolve the effective Confluence token from CLI, env, or config."""
    if cli_token:
        return cli_token
    if env_token:
        return env_token
    return get_default_token()
