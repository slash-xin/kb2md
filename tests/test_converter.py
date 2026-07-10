from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from bs4 import BeautifulSoup

from kb2md.converter import ConfluenceToMarkdown


@pytest.fixture
def converter(tmp_path: Path) -> ConfluenceToMarkdown:
    with patch("kb2md.converter.Confluence"):
        return ConfluenceToMarkdown("https://kb.cvte.com", "token123", use_chrome_cookies=False)


@patch("kb2md.converter.Confluence")
def test_converter_requires_url_and_token(mock_confluence):
    with pytest.raises(ValueError, match="confluence_url is required"):
        ConfluenceToMarkdown("", "token")
    with pytest.raises(ValueError, match="token is required"):
        ConfluenceToMarkdown("https://kb.cvte.com", "")


@patch("kb2md.converter.Confluence")
def test_converter_initializes_confluence(mock_confluence):
    ConfluenceToMarkdown("https://kb.cvte.com", "token123", use_chrome_cookies=False)
    mock_confluence.assert_called_once_with(url="https://kb.cvte.com", token="token123")


@patch("kb2md.converter.Confluence")
def test_confluence_to_markdown_basic(mock_confluence_class, tmp_path):
    mock_confluence = mock_confluence_class.return_value
    mock_confluence.get_page_by_id.return_value = {
        "title": "Test Page",
        "space": {"key": "SPACE", "name": "Space Name"},
        "version": {"by": {"displayName": "Author"}, "when": "2026-07-10"},
        "body": {"storage": {"value": "<p>Hello</p>"}},
    }
    mock_confluence.get_attachments_from_content.return_value = {"results": []}

    converter = ConfluenceToMarkdown("https://kb.cvte.com", "token123", use_chrome_cookies=False)
    result = converter.confluence_to_markdown(12345, output_dir=tmp_path)

    assert isinstance(result, Path)
    assert result.exists()
    assert result.name == "Test Page[12345].md"
    content = result.read_text(encoding="utf-8")
    assert "# Test Page" in content


@patch("kb2md.converter.Confluence")
def test_converter_loads_chrome_cookies_on_success(mock_confluence, tmp_path):
    with patch("kb2md.converter.chrome_cookies", return_value={"session": "abc"}):
        converter = ConfluenceToMarkdown("https://kb.cvte.com", "token123")
    assert converter.session_cookies == {"session": "abc"}


@patch("kb2md.converter.Confluence")
def test_converter_loads_chrome_cookies_failure_gracefully(mock_confluence, tmp_path):
    with patch("kb2md.converter.chrome_cookies", side_effect=RuntimeError("no chrome")):
        converter = ConfluenceToMarkdown("https://kb.cvte.com", "token123")
    assert converter.session_cookies is None


@patch("kb2md.converter.Confluence")
def test_converter_disabled_chrome_cookies(mock_confluence):
    converter = ConfluenceToMarkdown("https://kb.cvte.com", "token123", use_chrome_cookies=False)
    assert converter.session_cookies is None


@patch("kb2md.converter.Confluence")
def test_converter_accepts_manual_cookies(mock_confluence):
    converter = ConfluenceToMarkdown(
        "https://kb.cvte.com", "token123", use_chrome_cookies=False, manual_cookies={"a": "1"}
    )
    assert converter.session_cookies == {"a": "1"}


@patch("kb2md.converter.Confluence")
def test_converter_manual_cookies_preferred_over_chrome(mock_confluence):
    with patch("kb2md.converter.chrome_cookies", return_value={"session": "auto"}):
        converter = ConfluenceToMarkdown(
            "https://kb.cvte.com", "token123", manual_cookies={"session": "manual"}
        )
    assert converter.session_cookies == {"session": "manual"}


def test_create_placeholder_png(converter, tmp_path):
    output_path = tmp_path / "diagram.png"
    assert converter.create_placeholder_png("MyDiagram", output_path) is True
    assert output_path.exists()


def test_load_placeholder_fonts(converter):
    body_font, heading_font = converter._load_placeholder_fonts()
    assert body_font is not None
    assert heading_font is not None


def test_clean_cell_content_removes_wrapper_and_styles(converter):
    html = '<td><div class="content-wrapper">' '<span style="color:red">text</span></div></td>'
    soup = BeautifulSoup(html, "html.parser")
    cell = soup.find("td")
    converter.clean_cell_content(cell)
    assert "content-wrapper" not in str(cell)
    assert "style" not in str(cell)
    assert "text" in cell.get_text()


def test_clean_cell_content_br_replaced_with_space(converter):
    html = "<td>a<br/>b</td>"
    soup = BeautifulSoup(html, "html.parser")
    cell = soup.find("td")
    converter.clean_cell_content(cell)
    assert "a b" in cell.get_text()


def test_clean_cell_content_status_macro(converter):
    html = (
        '<td><ac:structured-macro ac:name="status">'
        '<ac:parameter ac:name="title">Done</ac:parameter>'
        "</ac:structured-macro></td>"
    )
    soup = BeautifulSoup(html, "html.parser")
    cell = soup.find("td")
    converter.clean_cell_content(cell)
    assert "[Done]" in cell.get_text()


def test_expand_rowspan_colspan(converter):
    html = """
    <table>
      <tr><th>A</th><th>B</th></tr>
      <tr><td rowspan="2">X</td><td>Y</td></tr>
      <tr><td>Z</td></tr>
    </table>
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    result = converter.expand_rowspan_colspan(table, soup)
    rows = result.find_all("tr")
    assert len(rows) == 3
    # Second row should have two cells after expansion
    assert len(rows[1].find_all(["td", "th"])) == 2


def test_expand_rowspan_colspan_empty_table(converter):
    html = "<table></table>"
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    result = converter.expand_rowspan_colspan(table, soup)
    assert result == table


def test_handle_complex_tables_with_rowspan(converter):
    html = """
    <table>
      <tr><th>A</th><th>B</th></tr>
      <tr><td rowspan="2">X</td><td>Y</td></tr>
      <tr><td>Z</td></tr>
    </table>
    """
    result = converter.handle_complex_tables(html)
    assert "rowspan" not in result
    assert "A" in result


def test_handle_complex_tables_nested(converter):
    html = """
    <table>
      <tr><td><table><tr><td>nested</td></tr></table></td></tr>
    </table>
    """
    result = converter.handle_complex_tables(html)
    assert "data-complex-table" in result


def test_parse_confluence_macros_drawio(converter):
    html = (
        '<ac:structured-macro ac:name="drawio">'
        '<ac:parameter ac:name="diagramName">diag</ac:parameter>'
        "</ac:structured-macro>"
    )
    mapping = {
        "att1": {
            "title": "diag",
            "local_path": "123_attach/diag.png",
        }
    }
    result = converter.parse_confluence_macros(html, mapping)
    assert 'src="123_attach/diag.png"' in result


def test_parse_confluence_macros_drawio_missing_attachment(converter):
    html = (
        '<ac:structured-macro ac:name="drawio">'
        '<ac:parameter ac:name="diagramName">missing</ac:parameter>'
        "</ac:structured-macro>"
    )
    result = converter.parse_confluence_macros(html, {})
    assert "[Diagram: missing]" in result


def test_parse_confluence_macros_image(converter):
    html = (
        '<ac:structured-macro ac:name="image">'
        '<ri:attachment ri:filename="pic.png" />'
        "</ac:structured-macro>"
    )
    mapping = {
        "att1": {
            "title": "pic.png",
            "local_path": "123_attach/pic.png",
        }
    }
    result = converter.parse_confluence_macros(html, mapping)
    assert 'src="123_attach/pic.png"' in result


def test_parse_confluence_macros_toc_removed(converter):
    html = '<ac:structured-macro ac:name="toc"></ac:structured-macro><p>text</p>'
    result = converter.parse_confluence_macros(html, {})
    assert "toc" not in result.lower()
    assert "text" in result


def test_parse_confluence_macros_code(converter):
    html = (
        '<ac:structured-macro ac:name="code">'
        '<ac:parameter ac:name="language">python</ac:parameter>'
        '<ac:plain-text-body>print("hi")</ac:plain-text-body>'
        "</ac:structured-macro>"
    )
    result = converter.parse_confluence_macros(html, {})
    placeholder = list(converter._code_blocks.keys())[0]
    assert placeholder in result
    assert 'print("hi")' in converter._code_blocks[placeholder]


def test_parse_confluence_macros_code_without_body(converter):
    html = (
        '<ac:structured-macro ac:name="code">'
        '<ac:parameter ac:name="language">python</ac:parameter>'
        "</ac:structured-macro>"
    )
    result = converter.parse_confluence_macros(html, {})
    assert "structured-macro" not in result


def test_process_confluence_users_and_dates_user_tag(converter):
    html = '<ac:link><ri:user ri:userkey="abc" /></ac:link>'
    converter.confluence.get_user_details_by_userkey.return_value = {
        "displayName": "Alice",
        "username": "alice",
    }
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "Alice(alice)" in result


def test_process_confluence_users_and_dates_user_failure(converter):
    html = '<ri:user ri:userkey="abc" />'
    converter.confluence.get_user_details_by_userkey.side_effect = RuntimeError("fail")
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "[User:abc]" in result


def test_process_confluence_users_and_dates_time_tag(converter):
    html = '<p><time datetime="2026-07-10" /></p>'
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "2026-07-10" in result


def test_process_confluence_users_and_dates_attachment_image(converter):
    html = '<ac:image><ri:attachment ri:filename="pic.png" /></ac:image>'
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "![pic](123_attach/pic.png)" in result


def test_process_confluence_users_and_dates_url_image(converter):
    html = '<ac:image><ri:url ri:value="https://example.com/img.png?x=1" /></ac:image>'
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "img.png" in result
    assert "img.png" in converter._url_images


def test_process_confluence_users_and_dates_page_link(converter):
    html = '<ac:link><ri:page ri:content-title="Target" /></ac:link>'
    converter.current_space_key = "SPACE"
    converter.confluence.get_page_id.return_value = 999
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "[Target]" in result
    assert "pageId=999" in result


def test_process_confluence_users_and_dates_page_link_not_found(converter):
    html = '<ac:link><ri:page ri:content-title="Missing" /></ac:link>'
    converter.current_space_key = "SPACE"
    converter.confluence.get_page_id.return_value = None
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "[Missing]" in result


def test_process_confluence_users_and_dates_task_list(converter):
    html = (
        "<ac:task-list>"
        "<ac:task><ac:task-body>Task 1</ac:task-body></ac:task>"
        "<ac:task><ac:task-body>Task 2</ac:task-body></ac:task>"
        "</ac:task-list>"
    )
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "Task 1" in result
    assert "Task 2" in result


def test_process_confluence_users_and_dates_task_list_in_table(converter):
    html = (
        "<table><tr><td>"
        "<ac:task-list>"
        "<ac:task><ac:task-body>A</ac:task-body></ac:task>"
        "<ac:task><ac:task-body>B</ac:task-body></ac:task>"
        "</ac:task-list>"
        "</td></tr></table>"
    )
    result = converter.process_confluence_users_and_dates(html, 123)
    assert "A ||| B" in result


def test_html_to_markdown_simple(converter):
    html = "<p>Hello</p>"
    result = converter.html_to_markdown(html, 123)
    assert "Hello" in result


def test_html_to_markdown_with_code_block(converter):
    html = (
        '<ac:structured-macro ac:name="code">'
        '<ac:parameter ac:name="language">python</ac:parameter>'
        "<ac:plain-text-body>print(1)</ac:plain-text-body>"
        "</ac:structured-macro>"
    )
    # parse_confluence_macros stores code blocks
    processed = converter.parse_confluence_macros(html, {})
    result = converter.html_to_markdown(processed, 123)
    assert "```python" in result
    assert "print(1)" in result


@patch("kb2md.converter.requests.get")
def test_download_url_images_with_cookies(mock_get, converter, tmp_path):
    converter._url_images = {"img.png": "https://example.com/img.png"}
    mock_response = MagicMock()
    mock_response.headers = {"content-type": "image/png"}
    mock_response.content = b"pngdata"
    mock_get.return_value = mock_response

    converter.session_cookies = {"session": "abc"}
    converter.download_url_images(tmp_path)

    assert (tmp_path / "img.png").exists()
    assert converter._url_images == {}


@patch("kb2md.converter.requests.get")
def test_download_url_images_fallback_direct(mock_get, converter, tmp_path):
    converter._url_images = {"img.png": "https://example.com/img.png"}

    def side_effect(url, **kwargs):
        response = MagicMock()
        response.headers = {"content-type": "image/png"}
        response.content = b"pngdata"
        if "cookies" in kwargs:
            response.raise_for_status.side_effect = RuntimeError("cookie failed")
        mock_get.return_value = response
        return response

    mock_get.side_effect = side_effect
    converter.session_cookies = None
    converter.download_url_images(tmp_path)

    assert (tmp_path / "img.png").exists()


@patch("kb2md.converter.requests.get")
def test_download_url_images_html_response_creates_placeholder(mock_get, converter, tmp_path):
    converter._url_images = {"img.png": "https://example.com/img.png"}
    mock_response = MagicMock()
    mock_response.headers = {"content-type": "text/html"}
    mock_response.content = b"html"
    mock_get.return_value = mock_response

    converter.session_cookies = None
    converter.download_url_images(tmp_path)

    assert (tmp_path / "img.png").exists()


def test_download_attachments_empty(converter, tmp_path):
    result = converter.download_attachments([], tmp_path, 123)
    assert result == {}


@patch("kb2md.converter.requests.get")
def test_download_attachments_with_session(mock_get, converter, tmp_path):
    mock_session = MagicMock()
    mock_response = MagicMock()
    mock_response.headers = {"content-type": "image/png"}
    mock_response.content = b"pngdata"
    mock_session.get.return_value = mock_response
    converter.confluence._session = mock_session

    attachments = [
        {
            "id": "att1",
            "title": "pic.png",
            "metadata": {"mediaType": "image/png"},
            "_links": {"download": "/download/att1"},
        }
    ]
    result = converter.download_attachments(attachments, tmp_path, 123)

    assert "att1" in result
    assert (tmp_path / "pic.png").exists()


@patch("kb2md.converter.requests.get")
def test_download_attachments_with_drawio(mock_get, converter, tmp_path):
    converter.confluence._session = None
    mock_get.side_effect = RuntimeError("download failed")
    attachments = [
        {
            "id": "att1",
            "title": "diagram",
            "metadata": {"mediaType": "application/vnd.jgraph.mxfile"},
            "_links": {"download": "/download/att1"},
        }
    ]
    result = converter.download_attachments(attachments, tmp_path, 123)

    assert "att1" in result
    assert (tmp_path / "diagram.drawio").exists()
    assert (tmp_path / "diagram.png").exists()


@patch("kb2md.converter.requests.get")
def test_download_attachments_image_placeholder(mock_get, converter, tmp_path):
    converter.confluence._session = None
    mock_get.side_effect = RuntimeError("download failed")
    attachments = [
        {
            "id": "att1",
            "title": "pic.png",
            "metadata": {"mediaType": "image/png"},
            "_links": {"download": "/download/att1"},
        }
    ]
    result = converter.download_attachments(attachments, tmp_path, 123)

    assert "att1" in result
    assert (tmp_path / "pic.png").exists()


@patch("kb2md.converter.requests.get")
def test_download_attachments_no_metadata(mock_get, converter, tmp_path):
    converter.confluence._session = None
    mock_get.side_effect = RuntimeError("download failed")
    attachments = [
        {
            "id": "att1",
            "title": "file.txt",
            "metadata": {},
            "_links": {"download": "/download/att1"},
        }
    ]
    result = converter.download_attachments(attachments, tmp_path, 123)

    assert "att1" in result
    assert (tmp_path / "file.txt").exists()


@patch("kb2md.converter.requests.get")
def test_download_attachments_uses_manual_cookies(mock_get, tmp_path):
    mock_response = MagicMock()
    mock_response.headers = {"content-type": "image/png"}
    mock_response.content = b"pngdata"
    mock_get.return_value = mock_response

    with patch("kb2md.converter.Confluence"):
        converter = ConfluenceToMarkdown(
            "https://kb.cvte.com",
            "token123",
            use_chrome_cookies=False,
            manual_cookies={"session": "abc"},
        )
        converter.confluence._session = None
        attachments = [
            {
                "id": "att1",
                "title": "pic.png",
                "metadata": {"mediaType": "image/png"},
                "_links": {"download": "/download/att1"},
            }
        ]
        converter.download_attachments(attachments, tmp_path, 123)

    call_kwargs = mock_get.call_args.kwargs
    assert call_kwargs["cookies"] == {"session": "abc"}
    assert (tmp_path / "pic.png").exists()
