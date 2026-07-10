"""Command-line interface for kb2md."""

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from kb2md import __version__, config, utils
from kb2md.converter import ConfluenceToMarkdown
from kb2md.subpage import SubpageDownloader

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

    if args.set_default_url:
        config.set_default_url(args.set_default_url)
        print(f"Default URL set to: {config.get_default_url()}")
        return 0

    if args.get_default_url:
        default_url = config.get_default_url()
        if default_url:
            print(default_url)
        else:
            print("No default URL configured.", file=sys.stderr)
            return 1
        return 0

    if not args.page_ref:
        LOGGER.error("Missing page reference. Provide a page ID or URL.")
        return 1

    if args.subpage and args.all_subpage:
        LOGGER.error("--subpage and --all-subpage are mutually exclusive.")
        return 1

    try:
        base_url, page_id_str = utils.parse_page_ref(args.page_ref)
    except ValueError as e:
        LOGGER.error("Invalid page reference: %s", e)
        return 1

    try:
        confluence_url = config.resolve_url(args.url, base_url)
    except ValueError as e:
        LOGGER.error("%s", e)
        return 1

    if not args.token:
        LOGGER.error("Missing Confluence token. Use --token or set CONFLUENCE_TOKEN.")
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    converter = ConfluenceToMarkdown(
        confluence_url=confluence_url,
        token=args.token,
        use_chrome_cookies=not args.no_chrome_cookies,
    )

    page_id = int(page_id_str)
    result_file = converter.confluence_to_markdown(page_id, output_dir=output_dir)
    LOGGER.info("Saved main page to: %s", result_file)

    if args.subpage or args.all_subpage:
        downloader = SubpageDownloader(converter)
        downloader.download_subpages(page_id, output_dir, recursive=args.all_subpage)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
