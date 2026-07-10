"""Subpage download logic for kb2md."""

import logging
from pathlib import Path

from kb2md.converter import ConfluenceToMarkdown

LOGGER = logging.getLogger(__name__)


class SubpageDownloader:
    """Download child pages of a Confluence page."""

    def __init__(self, converter: ConfluenceToMarkdown):
        self.converter = converter

    def download_subpages(
        self, page_id: int, output_dir: Path, recursive: bool = False
    ) -> None:
        """Download subpages of ``page_id`` into ``output_dir``.

        Direct children are placed in ``{page_id}_page/``.
        When ``recursive`` is True, descendants are placed in nested
        ``{child_id}_page/`` directories to preserve hierarchy.
        """
        visited: set[str] = set()
        self._download_children(page_id, output_dir, recursive, visited)

    def _download_children(
        self,
        page_id: int,
        output_dir: Path,
        recursive: bool,
        visited: set[str],
    ) -> None:
        page_id_str = str(page_id)
        if page_id_str in visited:
            return
        visited.add(page_id_str)

        try:
            response = self.converter.confluence.get_page_child_by_type(
                page_id, type="page", start=0, limit=500
            )
        except Exception as e:
            LOGGER.error("Failed to fetch children of page %s: %s", page_id, e)
            return

        children = response.get("results", [])
        if not children:
            LOGGER.info("No subpages found for page %s", page_id)
            return

        subpage_dir = output_dir / f"{page_id}_page"
        subpage_dir.mkdir(parents=True, exist_ok=True)

        for child in children:
            child_id = int(child["id"])
            if str(child_id) in visited:
                continue
            try:
                self.converter.confluence_to_markdown(child_id, output_dir=subpage_dir)
                LOGGER.info("Downloaded subpage %s into %s", child_id, subpage_dir)
            except Exception as e:
                LOGGER.warning("Failed to download subpage %s: %s", child_id, e)
                continue

            if recursive:
                child_subpage_dir = subpage_dir / f"{child_id}_page"
                self._download_children(child_id, subpage_dir, recursive, visited)
