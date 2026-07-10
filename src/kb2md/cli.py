"""Command-line interface for kb2md."""

import argparse
import logging
import os
from collections.abc import Sequence

from kb2md import __version__

LOGGER = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kb2md",
        description="Convert Confluence pages to local Markdown with attachments.",
    )
    parser.add_argument(
        "page_ref",
        nargs="?",
        help="Confluence page ID or URL",
    )
    parser.add_argument(
        "--url",
        default=os.getenv("CONFLUENCE_URL"),
        help="Confluence base URL (or set CONFLUENCE_URL)",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("CONFLUENCE_TOKEN"),
        help="Confluence token/PAT (or set CONFLUENCE_TOKEN)",
    )
    parser.add_argument(
        "--output-dir",
        default="./output",
        help="Directory to save generated markdown and attachments",
    )
    parser.add_argument(
        "--subpage",
        action="store_true",
        help="Download direct subpages into {page_id}_page/",
    )
    parser.add_argument(
        "--all-subpage",
        action="store_true",
        help="Recursively download all subpages",
    )
    parser.add_argument(
        "--no-chrome-cookies",
        action="store_true",
        help="Disable loading Chrome cookies for attachment download fallback",
    )
    parser.add_argument(
        "--set-default-url",
        dest="set_default_url",
        metavar="URL",
        help="Set the default Confluence URL and save it for future runs",
    )
    parser.add_argument(
        "--get-default-url",
        action="store_true",
        dest="get_default_url",
        help="Show the currently saved default Confluence URL",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the kb2md CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    # Stub: real implementation in Task 7
    LOGGER.info("kb2md %s", __version__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
