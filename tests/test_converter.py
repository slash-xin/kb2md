from pathlib import Path
from unittest.mock import patch

import pytest

from kb2md.converter import ConfluenceToMarkdown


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
