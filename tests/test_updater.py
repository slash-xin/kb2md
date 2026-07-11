"""Tests for kb2md.updater."""

import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from requests.exceptions import RequestException

from kb2md import config, updater


@pytest.fixture
def temp_config_dir(tmp_path, monkeypatch):
    """Use a temporary directory for config files during tests."""
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    return tmp_path


class TestGetLatestVersion:
    def test_returns_latest_version(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {"info": {"version": "0.3.0"}}

        with patch("kb2md.updater.requests.get", return_value=mock_response) as mock_get:
            result = updater.get_latest_version()

        assert result == "0.3.0"
        mock_get.assert_called_once_with(
            "https://pypi.org/pypi/kb2md/json",
            timeout=3.0,
        )

    def test_returns_none_on_network_error(self):
        with patch(
            "kb2md.updater.requests.get", side_effect=RequestException("network down")
        ) as mock_get:
            result = updater.get_latest_version()

        assert result is None
        mock_get.assert_called_once()

    def test_returns_none_on_timeout(self):
        with patch("kb2md.updater.requests.get", side_effect=TimeoutError()) as mock_get:
            result = updater.get_latest_version()

        assert result is None
        mock_get.assert_called_once()

    def test_returns_none_when_version_missing(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {"info": {}}

        with patch("kb2md.updater.requests.get", return_value=mock_response):
            result = updater.get_latest_version()

        assert result is None

    def test_returns_none_on_invalid_json(self):
        mock_response = MagicMock()
        mock_response.json.side_effect = ValueError("not json")

        with patch("kb2md.updater.requests.get", return_value=mock_response):
            result = updater.get_latest_version()

        assert result is None

    def test_uses_custom_timeout(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {"info": {"version": "0.3.0"}}

        with patch("kb2md.updater.requests.get", return_value=mock_response) as mock_get:
            updater.get_latest_version(timeout=10.0)

        mock_get.assert_called_once_with(
            "https://pypi.org/pypi/kb2md/json",
            timeout=10.0,
        )


class TestIsUpdateAvailable:
    def test_newer_version_available(self):
        assert updater.is_update_available("0.2.0", "0.3.0") is True

    def test_equal_version_not_available(self):
        assert updater.is_update_available("0.3.0", "0.3.0") is False

    def test_older_version_not_available(self):
        assert updater.is_update_available("0.3.0", "0.2.0") is False

    def test_prerelease_current(self):
        assert updater.is_update_available("0.3.0a1", "0.3.0") is True


class TestRunUpgrade:
    def test_runs_pip_upgrade(self):
        mock_result = MagicMock()
        mock_result.returncode = 0

        with patch("kb2md.updater.subprocess.run", return_value=mock_result) as mock_run:
            exit_code = updater.run_upgrade()

        assert exit_code == 0
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert Path(args[0]).name.startswith("python")
        assert "-m" in args
        assert "pip" in args
        assert "install" in args
        assert "--upgrade" in args
        assert "kb2md" in args

    def test_returns_subprocess_error_code(self):
        mock_result = MagicMock()
        mock_result.returncode = 1

        with patch("kb2md.updater.subprocess.run", return_value=mock_result):
            assert updater.run_upgrade() == 1

    def test_streams_output(self):
        mock_result = MagicMock()
        mock_result.returncode = 0

        with patch("kb2md.updater.subprocess.run", return_value=mock_result) as mock_run:
            updater.run_upgrade()

        kwargs = mock_run.call_args[1]
        assert kwargs.get("stdout") is not None
        assert kwargs.get("stderr") is not None


class TestUpdateChecker:
    def test_should_check_when_no_prior_check(self, temp_config_dir):
        checker = updater.UpdateChecker()
        assert checker.should_check() is True

    def test_should_check_after_cooldown(self, temp_config_dir):
        config.set_last_version_check(time.time() - 25 * 60 * 60)
        checker = updater.UpdateChecker(cooldown_seconds=24 * 60 * 60)
        assert checker.should_check() is True

    def test_should_not_check_within_cooldown(self, temp_config_dir):
        config.set_last_version_check(time.time())
        checker = updater.UpdateChecker(cooldown_seconds=24 * 60 * 60)
        assert checker.should_check() is False

    def test_check_in_background_starts_thread(self, temp_config_dir):
        checker = updater.UpdateChecker()
        started = threading.Event()
        original_target = checker._perform_check

        def _target() -> None:
            started.set()
            original_target()

        with patch("kb2md.updater.threading.Thread") as mock_thread_class:
            mock_thread = MagicMock()
            mock_thread_class.return_value = mock_thread
            checker.check_in_background()

        mock_thread_class.assert_called_once()
        kwargs = mock_thread_class.call_args[1]
        assert kwargs.get("target") == checker._perform_check
        assert kwargs.get("daemon") is True
        mock_thread.start.assert_called_once()

    def test_perform_check_caches_newer_version(self, temp_config_dir):
        checker = updater.UpdateChecker(cooldown_seconds=24 * 60 * 60)

        with patch("kb2md.updater.get_latest_version", return_value="0.3.0"):
            checker._perform_check()

        assert config.get_cached_latest_version() == "0.3.0"
        assert config.get_last_version_check() is not None

    def test_perform_check_caches_none(self, temp_config_dir):
        checker = updater.UpdateChecker()

        with patch("kb2md.updater.get_latest_version", return_value=None):
            checker._perform_check()

        assert config.get_cached_latest_version() is None

    def test_check_now_performs_foreground_check(self, temp_config_dir):
        checker = updater.UpdateChecker()

        with patch("kb2md.updater.get_latest_version", return_value="0.3.0") as mock_get:
            checker.check_now()

        mock_get.assert_called_once()
        assert config.get_cached_latest_version() == "0.3.0"
        assert config.get_last_version_check() is not None

    def test_check_now_does_not_raise_on_failure(self, temp_config_dir):
        checker = updater.UpdateChecker()

        with patch("kb2md.updater.get_latest_version", side_effect=RuntimeError("network down")):
            # Should not raise.
            checker.check_now()

    def test_get_available_update_when_newer(self, temp_config_dir, monkeypatch):
        monkeypatch.setattr(updater, "__version__", "0.2.0")
        config.set_cached_latest_version("0.3.0")
        checker = updater.UpdateChecker()

        assert checker.get_available_update() == "0.3.0"

    def test_get_available_update_when_equal(self, temp_config_dir, monkeypatch):
        monkeypatch.setattr(updater, "__version__", "0.3.0")
        config.set_cached_latest_version("0.3.0")
        checker = updater.UpdateChecker()

        assert checker.get_available_update() is None

    def test_get_available_update_when_none_cached(self, temp_config_dir):
        checker = updater.UpdateChecker()
        assert checker.get_available_update() is None

    def test_get_available_update_ignores_invalid_version(self, temp_config_dir, monkeypatch):
        monkeypatch.setattr(updater, "__version__", "0.2.0")
        config.set_cached_latest_version("not-a-version")
        checker = updater.UpdateChecker()

        assert checker.get_available_update() is None

    def test_does_not_raise_when_config_write_fails(self, temp_config_dir, monkeypatch):
        checker = updater.UpdateChecker()

        def _raise(*args: object, **kwargs: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(config, "set_version_check_result", _raise)

        with patch("kb2md.updater.get_latest_version", return_value="0.3.0"):
            # Should not raise.
            checker._perform_check()


class TestFormatUpdateMessage:
    def test_includes_versions_and_command(self):
        message = updater.format_update_message("0.3.0", "0.2.0")
        assert "0.3.0" in message
        assert "0.2.0" in message
        assert "kb2md update" in message
