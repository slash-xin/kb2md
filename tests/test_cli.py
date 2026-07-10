import pytest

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


def test_parser_get_default_url():
    parser = build_parser()
    args = parser.parse_args(["--get-default-url"])
    assert args.get_default_url is True
    assert args.page_ref is None


def test_main_stub_returns_zero():
    assert main([]) == 0


def test_main_version_flag_exits_cleanly():
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0
