"""Version check and self-update logic for kb2md."""

import logging
import subprocess  # nosec B404
import sys
import threading
import time

import requests
from packaging.version import InvalidVersion, Version

from kb2md import __version__, config

LOGGER = logging.getLogger(__name__)

PYPI_JSON_URL = "https://pypi.org/pypi/kb2md/json"
DEFAULT_CHECK_TIMEOUT_SECONDS = 3.0
DEFAULT_COOLDOWN_SECONDS = 24 * 60 * 60


def get_latest_version(timeout: float = DEFAULT_CHECK_TIMEOUT_SECONDS) -> str | None:
    """Fetch the latest released version of kb2md from PyPI.

    Returns ``None`` if the request fails, times out, or the response does not
    contain a usable version string.
    """
    try:
        response = requests.get(PYPI_JSON_URL, timeout=timeout)
        response.raise_for_status()
        data = response.json()
    except Exception as exc:  # noqa: BLE001
        LOGGER.debug("Failed to fetch latest version from PyPI: %s", exc)
        return None

    version = data.get("info", {}).get("version")
    return version if isinstance(version, str) else None


def is_update_available(current: str, latest: str) -> bool:
    """Return ``True`` when ``latest`` is a valid version newer than ``current``.

    Returns ``False`` if either string is not a valid PEP 440 version.
    """
    try:
        return Version(latest) > Version(current)
    except InvalidVersion:
        LOGGER.debug(
            "Cannot compare versions: current=%r latest=%r",
            current,
            latest,
        )
        return False


def run_upgrade() -> int:
    """Run ``pip install --upgrade kb2md`` and return the exit code.

    The subprocess inherits stdout and stderr so the user sees pip output in
    real time.
    """
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "kb2md"]
    LOGGER.info("Running upgrade: %s", " ".join(cmd))
    result = subprocess.run(  # nosec B603
        cmd,
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    return result.returncode


def format_update_message(latest: str, current: str) -> str:
    """Format the one-line notice shown after a command completes."""
    return (
        f"A new version of kb2md is available: {latest} "
        f"(current {current}). Run `kb2md update` to upgrade."
    )


class UpdateChecker:
    """Coordinates background version checks and cached results."""

    def __init__(self, cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS) -> None:
        self.cooldown_seconds = cooldown_seconds

    def should_check(self) -> bool:
        """Return ``True`` if enough time has passed since the last check."""
        last_check = config.get_last_version_check()
        if last_check is None:
            return True
        return time.time() - last_check >= self.cooldown_seconds

    def check_in_background(self) -> None:
        """Start a daemon thread that checks PyPI and caches the result."""
        threading.Thread(target=self._perform_check, daemon=True).start()

    def check_now(self) -> None:
        """Perform a foreground version check and cache the result."""
        self._perform_check()

    def _perform_check(self) -> None:
        """Query PyPI and cache the latest version plus check timestamp.

        Failures are swallowed so the background check never disturbs the main
        command.
        """
        try:
            latest = get_latest_version()
            config.set_version_check_result(latest, time.time())
        except Exception as exc:  # noqa: BLE001
            LOGGER.debug("Background version check failed: %s", exc)

    def get_available_update(self) -> str | None:
        """Return a cached newer version, or ``None`` if none is available."""
        latest = config.get_cached_latest_version()
        if latest is None:
            return None
        if is_update_available(__version__, latest):
            return latest
        return None
