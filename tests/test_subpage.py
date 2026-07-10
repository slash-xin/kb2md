from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, call

import pytest

from kb2md.converter import ConfluenceToMarkdown
from kb2md.subpage import SubpageDownloader


@pytest.fixture
def mock_converter(tmp_path: Path) -> MagicMock:
    converter = MagicMock(spec=ConfluenceToMarkdown)
    converter.confluence = MagicMock()
    converter.confluence_to_markdown.side_effect = lambda pid, output_dir: (
        Path(output_dir) / f"page[{pid}].md"
    )
    return converter


def test_download_direct_subpages(mock_converter: MagicMock, tmp_path: Path) -> None:
    mock_converter.confluence.get_page_child_by_type.return_value = {
        "results": [
            {"id": "111"},
            {"id": "222"},
        ]
    }

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=False)

    mock_converter.confluence.get_page_child_by_type.assert_called_once_with(
        100, type="page", start=0, limit=500
    )
    assert mock_converter.confluence_to_markdown.call_count == 2
    calls = [
        call(111, output_dir=tmp_path / "100_page"),
        call(222, output_dir=tmp_path / "100_page"),
    ]
    mock_converter.confluence_to_markdown.assert_has_calls(calls, any_order=True)


def test_download_recursive_subpages(mock_converter: MagicMock, tmp_path: Path) -> None:
    # Root has child 111, child 111 has child 222
    def child_results(page_id: int, **kwargs: Any) -> dict[str, list[dict[str, str]]]:
        if page_id == 100:
            return {"results": [{"id": "111"}]}
        if page_id == 111:
            return {"results": [{"id": "222"}]}
        return {"results": []}

    mock_converter.confluence.get_page_child_by_type.side_effect = child_results

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=True)

    # 100 -> 111 -> 222
    assert mock_converter.confluence_to_markdown.call_count == 2
    mock_converter.confluence_to_markdown.assert_any_call(111, output_dir=tmp_path / "100_page")
    mock_converter.confluence_to_markdown.assert_any_call(
        222, output_dir=tmp_path / "100_page" / "111_page"
    )


def test_download_subpages_no_children(mock_converter: MagicMock, tmp_path: Path) -> None:
    mock_converter.confluence.get_page_child_by_type.return_value = {"results": []}

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=False)

    mock_converter.confluence_to_markdown.assert_not_called()


def test_download_subpages_handles_list_response(mock_converter: MagicMock, tmp_path: Path) -> None:
    # Some Confluence / atlassian-python-api versions return a list directly.
    mock_converter.confluence.get_page_child_by_type.return_value = [
        {"id": "111"},
        {"id": "222"},
    ]

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=False)

    assert mock_converter.confluence_to_markdown.call_count == 2
    mock_converter.confluence_to_markdown.assert_any_call(111, output_dir=tmp_path / "100_page")
    mock_converter.confluence_to_markdown.assert_any_call(222, output_dir=tmp_path / "100_page")


def test_download_subpages_avoids_cycles(mock_converter: MagicMock, tmp_path: Path) -> None:
    # 100 -> 111 -> 100 (cycle)
    def child_results(page_id: int, **kwargs: Any) -> dict[str, list[dict[str, str]]]:
        if page_id == 100:
            return {"results": [{"id": "111"}]}
        if page_id == 111:
            return {"results": [{"id": "100"}]}
        return {"results": []}

    mock_converter.confluence.get_page_child_by_type.side_effect = child_results

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=True)

    # Should only download 111 once, not revisit 100
    assert mock_converter.confluence_to_markdown.call_count == 1


def test_download_subpages_deduplicates_shared_children(
    mock_converter: MagicMock, tmp_path: Path
) -> None:
    # 100 has children 111 and 222; both 111 and 222 have child 333
    def child_results(page_id: int, **kwargs: Any) -> dict[str, list[dict[str, str]]]:
        if page_id == 100:
            return {"results": [{"id": "111"}, {"id": "222"}]}
        if page_id in (111, 222):
            return {"results": [{"id": "333"}]}
        return {"results": []}

    mock_converter.confluence.get_page_child_by_type.side_effect = child_results

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=True)

    # 111, 222, and 333 should each be downloaded exactly once
    assert mock_converter.confluence_to_markdown.call_count == 3
    mock_converter.confluence_to_markdown.assert_any_call(111, output_dir=tmp_path / "100_page")
    mock_converter.confluence_to_markdown.assert_any_call(222, output_dir=tmp_path / "100_page")
    mock_converter.confluence_to_markdown.assert_any_call(
        333, output_dir=tmp_path / "100_page" / "111_page"
    )


def test_download_subpages_deduplicates_duplicate_siblings(
    mock_converter: MagicMock, tmp_path: Path
) -> None:
    mock_converter.confluence.get_page_child_by_type.return_value = {
        "results": [
            {"id": "111"},
            {"id": "111"},
            {"id": "222"},
        ]
    }

    downloader = SubpageDownloader(mock_converter)
    downloader.download_subpages(100, tmp_path, recursive=False)

    # Duplicate 111 in the same child list should only be downloaded once
    assert mock_converter.confluence_to_markdown.call_count == 2
    mock_converter.confluence_to_markdown.assert_any_call(111, output_dir=tmp_path / "100_page")
    mock_converter.confluence_to_markdown.assert_any_call(222, output_dir=tmp_path / "100_page")
