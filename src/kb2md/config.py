"""Persistent configuration for kb2md."""

import json
import logging
from pathlib import Path

from kb2md.utils import normalize_url

CONFIG_DIR = Path.home() / ".kb2md"
CONFIG_FILE = CONFIG_DIR / "config.json"

logger = logging.getLogger(__name__)


def get_default_url() -> str | None:
    """Return the configured default Confluence URL, or None."""
    if not CONFIG_FILE.exists():
        return None
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        url = data.get("default_url")
        return normalize_url(url) if url else None
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed to read config file %s: %s", CONFIG_FILE, exc)
        return None


def set_default_url(url: str) -> None:
    """Save ``url`` as the default Confluence URL."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {"default_url": normalize_url(url)}
        CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.error("Failed to write config file %s: %s", CONFIG_FILE, exc)
        raise RuntimeError(f"Could not save default URL to {CONFIG_FILE}: {exc}") from exc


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
