"""Command-line interface for kb2md."""

import argparse
from collections.abc import Sequence

from kb2md import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Run the kb2md CLI."""
    parser = argparse.ArgumentParser(prog="kb2md")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
