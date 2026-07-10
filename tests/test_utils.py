import pytest

from kb2md import utils


def test_parse_page_ref_with_id() -> None:
    base_url, page_id = utils.parse_page_ref("514437503")
    assert base_url is None
    assert page_id == "514437503"


def test_parse_page_ref_with_url() -> None:
    base_url, page_id = utils.parse_page_ref(
        "https://kb.cvte.com/pages/viewpage.action?pageId=514437503"
    )
    assert base_url == "https://kb.cvte.com"
    assert page_id == "514437503"


def test_parse_page_ref_with_url_in_path() -> None:
    base_url, page_id = utils.parse_page_ref("https://kb.cvte.com/display/SPACE/pageId/514437503")
    assert base_url == "https://kb.cvte.com"
    assert page_id == "514437503"


def test_parse_page_ref_valid_url_without_page_id() -> None:
    with pytest.raises(ValueError, match="Cannot parse page ID"):
        utils.parse_page_ref("https://kb.cvte.com/pages/viewpage.action")


def test_parse_page_ref_invalid() -> None:
    with pytest.raises(ValueError, match="Cannot parse page ID"):
        utils.parse_page_ref("not-a-url-or-id")


def test_normalize_url_trims_trailing_slash() -> None:
    assert utils.normalize_url("https://kb.cvte.com/") == "https://kb.cvte.com"
    assert utils.normalize_url("https://kb.cvte.com") == "https://kb.cvte.com"


def test_sanitize_filename_replaces_invalid_chars() -> None:
    assert utils.sanitize_filename("a<b>c:d/e\\f|g?h*i") == "a_b_c_d_e_f_g_h_i"
    assert utils.sanitize_filename("normal title") == "normal title"


def test_parse_cookie_string_parses_semicolon_pairs() -> None:
    assert utils.parse_cookie_string("a=1;b=2") == {"a": "1", "b": "2"}


def test_parse_cookie_string_parses_cookie_header() -> None:
    assert utils.parse_cookie_string("session=abc; path=/; domain=.cvte.com") == {
        "session": "abc",
        "path": "/",
        "domain": ".cvte.com",
    }


def test_parse_cookie_string_ignores_invalid_parts() -> None:
    assert utils.parse_cookie_string("a=1;invalid;b=2") == {"a": "1", "b": "2"}


def test_parse_cookie_string_strips_whitespace() -> None:
    assert utils.parse_cookie_string(" a = 1 ; b = 2 ") == {"a": "1", "b": "2"}


def test_parse_cookie_string_empty() -> None:
    assert utils.parse_cookie_string("") == {}
