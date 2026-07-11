"""Persistent configuration for kb2md."""

import json
import logging
import os
import stat
import uuid
from contextlib import suppress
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


def _atomic_write(path: Path, content: str, mode: int) -> None:
    """Write ``content`` to ``path`` atomically with the given permissions.

    Writes to a temporary file in the same directory with ``mode``, then
    atomically replaces ``path``. This ensures the file is never world-readable,
    even transiently, and that readers always see a complete file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.parent.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)

    tmp_path = path.with_suffix(f".tmp.{uuid.uuid4().hex}")
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_path, path)
        # Ensure final permissions are restrictive even if replace preserved old ones.
        path.chmod(mode)
    except Exception:
        with suppress(OSError):
            tmp_path.unlink()
        raise


def _save_config(data: dict[str, Any]) -> None:
    """Save ``data`` to the config file with restrictive permissions."""
    try:
        _atomic_write(
            CONFIG_FILE,
            json.dumps(data, indent=2),
            stat.S_IRUSR | stat.S_IWUSR,
        )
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


def get_last_version_check() -> float | None:
    """Return the timestamp of the last background version check, or None."""
    value = _load_config().get("last_version_check")
    return float(value) if isinstance(value, (int, float)) else None


def set_last_version_check(timestamp: float) -> None:
    """Save ``timestamp`` as the last background version check time."""
    data = _load_config()
    data["last_version_check"] = timestamp
    _save_config(data)


def get_cached_latest_version() -> str | None:
    """Return the latest version cached from PyPI, or None."""
    version = _load_config().get("latest_version")
    return version if version else None


def set_cached_latest_version(version: str | None) -> None:
    """Cache ``version`` as the latest version available on PyPI."""
    data = _load_config()
    if version:
        data["latest_version"] = version
    else:
        data.pop("latest_version", None)
    _save_config(data)


def set_version_check_result(version: str | None, timestamp: float) -> None:
    """Atomically cache ``version`` and ``timestamp`` in a single write."""
    data = _load_config()
    if version:
        data["latest_version"] = version
    else:
        data.pop("latest_version", None)
    data["last_version_check"] = timestamp
    _save_config(data)
