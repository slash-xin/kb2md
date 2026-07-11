"""Command-line interface for kb2md."""

import argparse
import logging
import os
import platform
import sys
from collections.abc import Sequence
from pathlib import Path

from kb2md import __version__, config, updater, utils
from kb2md.converter import ConfluenceToMarkdown
from kb2md.subpage import SubpageDownloader

LOGGER = logging.getLogger(__name__)

WINDOWS_COOKIE_WARNING = (
    "Auto-loading Chrome cookies is not supported on Windows; "
    "it is available on macOS and Linux. "
    "On Windows, attachment downloads require a manual cookie. "
    "Use --cookie 'key1=value1; key2=value2' from your logged-in browser. "
    "You can use the Cookie Tool extension to copy cookies quickly: "
    "https://chromewebstore.google.com/detail/cookie-tool/gfmallmkikahpafdljpnolhgbhgkheja"
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kb2md",
        description="Convert Confluence pages to local Markdown with attachments.",
    )
    parser.add_argument(
        "page_ref",
        nargs="?",
        help="Confluence page ID, URL, or 'update' to upgrade kb2md",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="With 'update', only check for a newer version without installing",
    )
    parser.add_argument(
        "--url",
        default=os.getenv("CONFLUENCE_URL"),
        help="Confluence base URL (or set CONFLUENCE_URL)",
    )
    parser.add_argument(
        "--token",
        help="Confluence token/PAT (or set CONFLUENCE_TOKEN, or use --set-default-token)",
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
        "--cookie",
        help=(
            "Manual cookie string for attachment download "
            "(e.g. 'key1=value1; key2=value2'). Required on Windows."
        ),
    )
    parser.add_argument(
        "--set-default-url",
        dest="set_default_url",
        metavar="URL",
        help="Set the default Confluence URL and save it for future runs",
    )
    parser.add_argument(
        "--set-default-token",
        dest="set_default_token",
        metavar="TOKEN",
        help="Set the default Confluence token/PAT and save it for future runs",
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


def _is_config_command(args: argparse.Namespace) -> bool:
    """Return True if the user invoked a config-only command."""
    return (
        args.set_default_url is not None
        or args.set_default_token is not None
        or args.get_default_url
    )


def _handle_update_command(args: argparse.Namespace, checker: updater.UpdateChecker) -> int:
    """Handle the 'update' pseudo-command; return exit code."""
    if args.check:
        checker.check_now()
        available = checker.get_available_update()
        if available:
            print(updater.format_update_message(available, __version__))
        else:
            print(f"kb2md is up to date ({__version__}).")
        return 0
    return updater.run_upgrade()


def _handle_default_config_args(args: argparse.Namespace) -> int | None:
    """Handle config commands; return exit code or None."""
    if not _is_config_command(args):
        return None

    if args.page_ref:
        LOGGER.error("Config commands cannot be used with a page reference.")
        return 1

    if args.set_default_url:
        config.set_default_url(args.set_default_url)
        print(f"Default URL set to: {config.get_default_url()}")

    if args.set_default_token is not None:
        token = args.set_default_token.strip()
        if not token:
            LOGGER.error("--set-default-token requires a non-empty token.")
            return 1
        config.set_default_token(token)
        print("Default token saved.")

    if args.get_default_url:
        default_url = config.get_default_url()
        if default_url:
            print(default_url)
        else:
            print("No default URL configured.", file=sys.stderr)
            return 1

    return 0


def _validate_args(args: argparse.Namespace) -> int | None:
    """Validate positional/mutually-exclusive arguments; return exit code or None."""
    # Using LOGGER.error instead of parser.error because ArgumentParser.error()
    # raises SystemExit, making return-code assertions in unit tests harder.
    if args.check and args.page_ref != "update":
        LOGGER.error("--check can only be used with the 'update' command.")
        return 1

    if not args.page_ref:
        LOGGER.error("Missing page reference. Provide a page ID or URL.")
        return 1

    if args.subpage and args.all_subpage:
        LOGGER.error("--subpage and --all-subpage are mutually exclusive.")
        return 1

    return None


def _warn_if_windows_without_cookie(args: argparse.Namespace) -> None:
    """Warn Windows users that attachments require a manual cookie."""
    if platform.system() != "Windows":
        return
    if args.cookie or args.no_chrome_cookies:
        return
    LOGGER.warning(WINDOWS_COOKIE_WARNING)


def _resolve_conversion_inputs(args: argparse.Namespace) -> tuple[str, int] | int:
    """Resolve URL and page ID from CLI args; return (url, page_id) or exit code."""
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

    try:
        page_id = int(page_id_str)
    except ValueError:
        LOGGER.error("Invalid page ID: %r is not a number.", page_id_str)
        return 1

    return confluence_url, page_id


def _run_conversion(
    confluence_url: str,
    page_id: int,
    token: str,
    args: argparse.Namespace,
) -> int:
    """Run the main conversion and optional subpage download."""
    try:
        output_dir = Path(args.output_dir)
        converter = ConfluenceToMarkdown(
            confluence_url=confluence_url,
            token=token,
            use_chrome_cookies=not args.no_chrome_cookies,
            manual_cookies=utils.parse_cookie_string(args.cookie) if args.cookie else None,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        result_file = converter.confluence_to_markdown(page_id, output_dir=output_dir)
        LOGGER.info("Saved main page to: %s", result_file)

        if args.subpage or args.all_subpage:
            downloader = SubpageDownloader(converter)
            downloader.download_subpages(page_id, output_dir, recursive=args.all_subpage)
    except Exception as e:  # noqa: BLE001 - top-level CLI error handler
        LOGGER.error("Conversion failed: %s", e, exc_info=args.verbose)
        return 1

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the kb2md CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    checker = updater.UpdateChecker()

    if args.page_ref == "update":
        return _handle_update_command(args, checker)

    # Start a background version check for normal commands so the user can be
    # notified after the main work finishes. Config-only commands are excluded
    # because they return immediately.
    if not _is_config_command(args) and checker.should_check():
        checker.check_in_background()

    if (result := _handle_default_config_args(args)) is not None:
        return result

    if (result := _validate_args(args)) is not None:
        return result

    resolved = _resolve_conversion_inputs(args)
    if isinstance(resolved, int):
        return resolved
    confluence_url, page_id = resolved

    token = config.resolve_token(args.token, os.getenv("CONFLUENCE_TOKEN"))
    if not token:
        LOGGER.error(
            "Missing Confluence token. Use --token, set CONFLUENCE_TOKEN, "
            "or use --set-default-token."
        )
        return 1

    _warn_if_windows_without_cookie(args)

    result = _run_conversion(confluence_url, page_id, token, args)

    if (available := checker.get_available_update()) is not None:
        print(
            updater.format_update_message(available, __version__),
            file=sys.stderr,
        )

    return result


if __name__ == "__main__":
    raise SystemExit(main())
