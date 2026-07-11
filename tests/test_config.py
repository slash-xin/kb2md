import os
from pathlib import Path

import pytest

from kb2md import config


@pytest.fixture
def temp_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use a temporary directory for config files during tests."""
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    return tmp_path


def test_get_default_url_when_not_set(temp_config_dir: Path) -> None:
    assert config.get_default_url() is None


def test_set_and_get_default_url(temp_config_dir: Path) -> None:
    config.set_default_url("https://kb.cvte.com/")
    assert config.get_default_url() == "https://kb.cvte.com"
    assert config.CONFIG_FILE.exists()


def test_set_default_url_preserves_token(temp_config_dir: Path) -> None:
    config.set_default_token("secret-token")
    config.set_default_url("https://kb.cvte.com/")
    assert config.get_default_token() == "secret-token"


def test_set_default_token_preserves_url(temp_config_dir: Path) -> None:
    config.set_default_url("https://kb.cvte.com/")
    config.set_default_token("secret-token")
    assert config.get_default_url() == "https://kb.cvte.com"


def test_get_default_token_when_not_set(temp_config_dir: Path) -> None:
    assert config.get_default_token() is None


def test_set_and_get_default_token(temp_config_dir: Path) -> None:
    config.set_default_token("secret-token")
    assert config.get_default_token() == "secret-token"


def test_config_file_has_restrictive_permissions(temp_config_dir: Path) -> None:
    config.set_default_token("secret-token")
    dir_mode = config.CONFIG_DIR.stat().st_mode
    file_mode = config.CONFIG_FILE.stat().st_mode
    # Owner only: directory 0o700, file 0o600
    assert dir_mode & 0o777 == 0o700
    assert file_mode & 0o777 == 0o600


def test_config_file_permissions_fixed_on_existing_file(temp_config_dir: Path) -> None:
    # Create a file with loose permissions, then save token and verify it is tightened.
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config.CONFIG_FILE.write_text('{"default_url": "https://example.com"}', encoding="utf-8")
    config.CONFIG_FILE.chmod(0o644)

    config.set_default_token("secret-token")

    file_mode = config.CONFIG_FILE.stat().st_mode
    assert file_mode & 0o777 == 0o600
    assert config.get_default_url() == "https://example.com"
    assert config.get_default_token() == "secret-token"


def test_get_default_url_with_invalid_json(
    temp_config_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    config.CONFIG_FILE.write_text("not valid json", encoding="utf-8")
    assert config.get_default_url() is None
    assert "Failed to read config file" in caplog.text


def test_set_default_url_raises_on_write_error(
    temp_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _raise(*args: object, **kwargs: object) -> int:
        raise OSError("permission denied")

    monkeypatch.setattr(os, "open", _raise)

    with pytest.raises(RuntimeError, match="Could not save configuration"):
        config.set_default_url("https://kb.cvte.com")


def test_resolve_url_priority_cli(temp_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config.set_default_url("https://default.example.com")
    monkeypatch.delenv("CONFLUENCE_URL", raising=False)
    resolved = config.resolve_url("https://cli.example.com", None)
    assert resolved == "https://cli.example.com"


def test_resolve_url_priority_env(temp_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config.set_default_url("https://default.example.com")
    monkeypatch.setenv("CONFLUENCE_URL", "https://env.example.com")
    resolved = config.resolve_url(None, os.environ.get("CONFLUENCE_URL"))
    assert resolved == "https://env.example.com"


def test_resolve_url_falls_back_to_config(temp_config_dir: Path) -> None:
    config.set_default_url("https://default.example.com")
    resolved = config.resolve_url(None, None)
    assert resolved == "https://default.example.com"


def test_resolve_url_raises_when_missing(temp_config_dir: Path) -> None:
    with pytest.raises(ValueError, match="No Confluence URL provided"):
        config.resolve_url(None, None)


def test_resolve_token_priority_cli(temp_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config.set_default_token("default-token")
    monkeypatch.delenv("CONFLUENCE_TOKEN", raising=False)
    resolved = config.resolve_token("cli-token", None)
    assert resolved == "cli-token"


def test_resolve_token_priority_env(temp_config_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config.set_default_token("default-token")
    monkeypatch.setenv("CONFLUENCE_TOKEN", "env-token")
    resolved = config.resolve_token(None, os.environ.get("CONFLUENCE_TOKEN"))
    assert resolved == "env-token"


def test_resolve_token_falls_back_to_config(temp_config_dir: Path) -> None:
    config.set_default_token("default-token")
    resolved = config.resolve_token(None, None)
    assert resolved == "default-token"


def test_resolve_token_returns_none_when_missing(temp_config_dir: Path) -> None:
    assert config.resolve_token(None, None) is None


def test_set_cached_latest_version_clears_existing_version(temp_config_dir: Path) -> None:
    config.set_cached_latest_version("0.3.0")
    config.set_cached_latest_version(None)
    assert config.get_cached_latest_version() is None


def test_set_version_check_result_caches_both_fields(temp_config_dir: Path) -> None:
    config.set_version_check_result("0.3.0", 1234567890.0)
    assert config.get_cached_latest_version() == "0.3.0"
    assert config.get_last_version_check() == 1234567890.0


def test_set_version_check_result_clears_version_when_none(temp_config_dir: Path) -> None:
    config.set_cached_latest_version("0.3.0")
    config.set_version_check_result(None, 1234567890.0)
    assert config.get_cached_latest_version() is None
    assert config.get_last_version_check() == 1234567890.0
