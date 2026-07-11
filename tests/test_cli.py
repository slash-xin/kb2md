import sys
from unittest.mock import patch

import pytest

from kb2md import config
from kb2md.cli import build_parser, main


def test_parser_accepts_page_id():
    parser = build_parser()
    args = parser.parse_args(["514437503"])
    assert args.page_ref == "514437503"


def test_parser_accepts_url():
    parser = build_parser()
    args = parser.parse_args(["https://kb.cvte.com/pages/viewpage.action?pageId=514437503"])
    assert args.page_ref == "https://kb.cvte.com/pages/viewpage.action?pageId=514437503"


def test_parser_default_output_dir():
    parser = build_parser()
    args = parser.parse_args(["514437503"])
    assert args.output_dir == "./output"


def test_parser_flags():
    parser = build_parser()
    args = parser.parse_args(
        [
            "514437503",
            "--url",
            "https://kb.cvte.com",
            "--token",
            "tok",
            "--output-dir",
            "./out",
            "--subpage",
            "--no-chrome-cookies",
            "--verbose",
        ]
    )
    assert args.url == "https://kb.cvte.com"
    assert args.token == "tok"
    assert args.output_dir == "./out"
    assert args.subpage is True
    assert args.all_subpage is False
    assert args.no_chrome_cookies is True
    assert args.verbose is True


def test_parser_set_default_url():
    parser = build_parser()
    args = parser.parse_args(["--set-default-url", "https://kb.cvte.com"])
    assert args.set_default_url == "https://kb.cvte.com"
    assert args.page_ref is None


def test_parser_set_default_token():
    parser = build_parser()
    args = parser.parse_args(["--set-default-token", "secret-token"])
    assert args.set_default_token == "secret-token"
    assert args.page_ref is None


def test_parser_get_default_url():
    parser = build_parser()
    args = parser.parse_args(["--get-default-url"])
    assert args.get_default_url is True
    assert args.page_ref is None


def test_main_returns_error_without_page_ref():
    assert main([]) == 1


def test_main_version_flag_exits_cleanly():
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0


def test_main_set_default_url(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "--set-default-url", "https://kb.cvte.com"]):
        assert main() == 0

    assert config.get_default_url() == "https://kb.cvte.com"


def test_main_set_default_token(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "--set-default-token", "secret-token"]):
        assert main() == 0

    assert config.get_default_token() == "secret-token"


def test_main_set_default_url_and_token_together(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "--set-default-url",
            "https://kb.cvte.com",
            "--set-default-token",
            "secret-token",
        ],
    ):
        assert main() == 0

    assert config.get_default_url() == "https://kb.cvte.com"
    assert config.get_default_token() == "secret-token"


def test_main_get_default_url(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    config.set_default_url("https://kb.cvte.com")

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "--get-default-url"]):
        assert main() == 0

    captured = capsys.readouterr()
    assert "https://kb.cvte.com" in captured.out


def test_main_missing_page_ref():
    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md"]):
        assert main() != 0


@patch("kb2md.cli.ConfluenceToMarkdown")
@patch("kb2md.cli.SubpageDownloader")
def test_main_downloads_page(mock_downloader, mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "123",
            "--url",
            "https://kb.cvte.com",
            "--token",
            "tok",
            "--output-dir",
            str(output_dir),
        ],
    ):
        assert main() == 0

    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="tok",
        use_chrome_cookies=True,
        manual_cookies=None,
    )
    mock_converter_instance.confluence_to_markdown.assert_called_once_with(
        123, output_dir=output_dir
    )


@patch("kb2md.cli.ConfluenceToMarkdown")
@patch("kb2md.cli.SubpageDownloader")
def test_main_downloads_with_subpage(mock_downloader, mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "123",
            "--url",
            "https://kb.cvte.com",
            "--token",
            "tok",
            "--subpage",
            "--output-dir",
            str(output_dir),
        ],
    ):
        assert main() == 0

    mock_downloader.assert_called_once_with(mock_converter_instance)
    mock_downloader.return_value.download_subpages.assert_called_once_with(
        123, output_dir, recursive=False
    )


@patch("kb2md.cli.ConfluenceToMarkdown")
@patch("kb2md.cli.SubpageDownloader")
def test_main_downloads_with_all_subpage(mock_downloader, mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "123",
            "--url",
            "https://kb.cvte.com",
            "--token",
            "tok",
            "--all-subpage",
            "--output-dir",
            str(output_dir),
        ],
    ):
        assert main() == 0

    mock_downloader.assert_called_once_with(mock_converter_instance)
    mock_downloader.return_value.download_subpages.assert_called_once_with(
        123, output_dir, recursive=True
    )


def test_main_get_default_url_missing(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "--get-default-url"]):
        assert main() == 1

    captured = capsys.readouterr()
    assert "No default URL configured" in captured.err


def test_main_set_default_url_with_page_ref(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            ["kb2md", "123", "--set-default-url", "https://kb.cvte.com"],
        ),
    ):
        assert main() == 1

    assert "Config commands cannot be used with a page reference" in caplog.text


def test_main_get_default_url_with_page_ref(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            ["kb2md", "123", "--get-default-url"],
        ),
    ):
        assert main() == 1

    assert "Config commands cannot be used with a page reference" in caplog.text


def test_main_set_default_token_with_page_ref(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            ["kb2md", "123", "--set-default-token", "secret-token"],
        ),
    ):
        assert main() == 1

    assert "Config commands cannot be used with a page reference" in caplog.text


def test_main_set_default_token_empty(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(sys, "argv", ["kb2md", "--set-default-token", ""]),
    ):
        assert main() == 1

    assert "non-empty token" in caplog.text


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_uses_env_token(mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setenv("CONFLUENCE_TOKEN", "env-token")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "123",
            "--url",
            "https://kb.cvte.com",
            "--output-dir",
            str(output_dir),
        ],
    ):
        assert main() == 0

    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="env-token",
        use_chrome_cookies=True,
        manual_cookies=None,
    )


def test_main_mutually_exclusive_subpage_flags(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(
        sys,
        "argv",
        [
            "kb2md",
            "123",
            "--url",
            "https://kb.cvte.com",
            "--token",
            "tok",
            "--subpage",
            "--all-subpage",
        ],
    ):
        assert main() == 1


def test_main_invalid_page_ref(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(
        sys, "argv", ["kb2md", "not-a-valid-ref", "--url", "https://kb.cvte.com", "--token", "tok"]
    ):
        assert main() == 1


def test_main_non_numeric_page_id(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(
        sys,
        "argv",
        ["kb2md", "https://kb.cvte.com/pages/viewpage.action?pageId=abc", "--token", "tok"],
    ):
        assert main() == 1


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_conversion_failure_logs_error(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.side_effect = RuntimeError("network down")

    output_dir = tmp_path / "out"
    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            [
                "kb2md",
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--output-dir",
                str(output_dir),
            ],
        ),
    ):
        assert main() == 1

    assert "Conversion failed" in caplog.text
    assert "network down" in caplog.text


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_output_dir_creation_failure_logs_error(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    output_dir = tmp_path / "out"
    output_dir.mkdir()
    output_dir.chmod(0o555)

    try:
        with (
            caplog.at_level("ERROR", logger="kb2md.cli"),
            patch.object(
                sys,
                "argv",
                [
                    "kb2md",
                    "123",
                    "--url",
                    "https://kb.cvte.com",
                    "--token",
                    "tok",
                    "--output-dir",
                    str(output_dir / "nested"),
                ],
            ),
        ):
            assert main() == 1
    finally:
        output_dir.chmod(0o755)

    assert "Conversion failed" in caplog.text


def test_main_missing_url_and_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "123", "--token", "tok"]):
        assert main() == 1


def test_main_missing_token(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with patch.object(sys, "argv", ["kb2md", "123", "--url", "https://kb.cvte.com"]):
        assert main() == 1


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_uses_default_token_from_config(mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    config.set_default_url("https://kb.cvte.com")
    config.set_default_token("default-token")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with patch.object(
        sys,
        "argv",
        ["kb2md", "123", "--output-dir", str(output_dir)],
    ):
        assert main() == 0

    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="default-token",
        use_chrome_cookies=True,
        manual_cookies=None,
    )


@patch("kb2md.cli.Path.mkdir")
@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_output_dir_mkdir_mocked_failure_logs_error(
    mock_converter, mock_mkdir, tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_mkdir.side_effect = PermissionError("permission denied")

    output_dir = tmp_path / "out"
    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            [
                "kb2md",
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--output-dir",
                str(output_dir),
            ],
        ),
    ):
        assert main() == 1

    assert "Conversion failed" in caplog.text
    assert "permission denied" in caplog.text


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_converter_constructor_failure_logs_error(
    mock_converter, tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter.side_effect = RuntimeError("constructor failed")

    output_dir = tmp_path / "out"
    with (
        caplog.at_level("ERROR", logger="kb2md.cli"),
        patch.object(
            sys,
            "argv",
            [
                "kb2md",
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--output-dir",
                str(output_dir),
            ],
        ),
    ):
        assert main() == 1

    assert "Conversion failed" in caplog.text
    assert "constructor failed" in caplog.text


def test_parser_accepts_cookie():
    parser = build_parser()
    args = parser.parse_args(["123", "--cookie", "a=1;b=2"])
    assert args.cookie == "a=1;b=2"


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_warns_on_windows_without_cookie(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Windows")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert (
            main(
                [
                    "123",
                    "--url",
                    "https://kb.cvte.com",
                    "--token",
                    "tok",
                    "--output-dir",
                    str(output_dir),
                ]
            )
            == 0
        )

    assert "Auto-loading Chrome cookies is not supported on Windows" in caplog.text
    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="tok",
        use_chrome_cookies=True,
        manual_cookies=None,
    )


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_no_warning_on_mac_without_cookie(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Darwin")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert (
            main(
                [
                    "123",
                    "--url",
                    "https://kb.cvte.com",
                    "--token",
                    "tok",
                    "--output-dir",
                    str(output_dir),
                ]
            )
            == 0
        )

    assert "kb2md can only auto-load Chrome cookies on macOS" not in caplog.text


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_no_warning_on_windows_with_cookie(mock_converter, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Windows")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert (
            main(
                [
                    "123",
                    "--url",
                    "https://kb.cvte.com",
                    "--token",
                    "tok",
                    "--cookie",
                    "a=1;b=2",
                    "--output-dir",
                    str(output_dir),
                ]
            )
            == 0
        )

    assert "kb2md can only auto-load Chrome cookies on macOS" not in caplog.text


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_passes_manual_cookies(mock_converter, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    assert (
        main(
            [
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--cookie",
                "a=1;b=2",
                "--output-dir",
                str(output_dir),
            ]
        )
        == 0
    )

    mock_converter.assert_called_once_with(
        confluence_url="https://kb.cvte.com",
        token="tok",
        use_chrome_cookies=True,
        manual_cookies={"a": "1", "b": "2"},
    )


@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_no_warning_when_chrome_cookies_disabled(
    mock_converter, tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr("kb2md.cli.platform.system", lambda: "Windows")

    from kb2md.cli import main

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    output_dir = tmp_path / "out"
    with caplog.at_level("WARNING", logger="kb2md.cli"):
        assert (
            main(
                [
                    "123",
                    "--url",
                    "https://kb.cvte.com",
                    "--token",
                    "tok",
                    "--no-chrome-cookies",
                    "--output-dir",
                    str(output_dir),
                ]
            )
            == 0
        )

    assert "kb2md can only auto-load Chrome cookies on macOS" not in caplog.text


def test_parser_accepts_update():
    parser = build_parser()
    args = parser.parse_args(["update"])
    assert args.page_ref == "update"


def test_parser_accepts_update_check():
    parser = build_parser()
    args = parser.parse_args(["update", "--check"])
    assert args.page_ref == "update"
    assert args.check is True


@patch("kb2md.cli.updater.run_upgrade")
def test_main_update_runs_upgrade(mock_run_upgrade, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    mock_run_upgrade.return_value = 0

    from kb2md.cli import main

    assert main(["update"]) == 0
    mock_run_upgrade.assert_called_once()


@patch("kb2md.cli.updater.UpdateChecker")
def test_main_update_check_shows_available_update(
    mock_checker_class, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_checker = mock_checker_class.return_value
    mock_checker.get_available_update.return_value = "0.3.0"

    from kb2md.cli import main

    assert main(["update", "--check"]) == 0
    mock_checker.check_now.assert_called_once()

    captured = capsys.readouterr()
    assert "0.3.0" in captured.out
    assert "kb2md update" in captured.out


@patch("kb2md.cli.updater.UpdateChecker")
def test_main_update_check_shows_up_to_date(mock_checker_class, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_checker = mock_checker_class.return_value
    mock_checker.get_available_update.return_value = None

    from kb2md.cli import main

    assert main(["update", "--check"]) == 0
    mock_checker.check_now.assert_called_once()

    captured = capsys.readouterr()
    assert "up to date" in captured.out


@patch("kb2md.cli.updater.UpdateChecker")
@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_starts_background_check(mock_converter, mock_checker_class, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    mock_checker = mock_checker_class.return_value
    mock_checker.should_check.return_value = True
    mock_checker.get_available_update.return_value = None

    from kb2md.cli import main

    assert (
        main(
            [
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--output-dir",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )

    mock_checker.check_in_background.assert_called_once()


@patch("kb2md.cli.updater.UpdateChecker")
@patch("kb2md.cli.ConfluenceToMarkdown")
def test_main_prints_update_notification(
    mock_converter, mock_checker_class, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_converter_instance = mock_converter.return_value
    mock_converter_instance.confluence_to_markdown.return_value = tmp_path / "page[123].md"

    mock_checker = mock_checker_class.return_value
    mock_checker.should_check.return_value = False
    mock_checker.get_available_update.return_value = "0.3.0"

    from kb2md.cli import main

    assert (
        main(
            [
                "123",
                "--url",
                "https://kb.cvte.com",
                "--token",
                "tok",
                "--output-dir",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )

    captured = capsys.readouterr()
    assert "0.3.0" in captured.err
    assert "kb2md update" in captured.err


@patch("kb2md.cli.updater.UpdateChecker")
def test_main_update_does_not_start_background_check(mock_checker_class, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_checker = mock_checker_class.return_value

    from kb2md.cli import main

    with patch("kb2md.cli.updater.run_upgrade", return_value=0):
        assert main(["update"]) == 0

    mock_checker.check_in_background.assert_not_called()


@patch("kb2md.cli.updater.UpdateChecker")
def test_main_config_command_does_not_start_background_check(
    mock_checker_class, tmp_path, monkeypatch
):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    mock_checker = mock_checker_class.return_value

    from kb2md.cli import main

    assert main(["--set-default-url", "https://kb.cvte.com"]) == 0
    mock_checker.check_in_background.assert_not_called()


def test_main_check_without_update_returns_error(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)

    from kb2md.cli import main

    with caplog.at_level("ERROR", logger="kb2md.cli"):
        assert main(["123", "--check", "--url", "https://kb.cvte.com", "--token", "tok"]) == 1

    assert "--check can only be used with the 'update' command" in caplog.text
