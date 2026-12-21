# Command-line entry point: `sfs-parser fetch | parse | lookup | export`. This file
# only builds the argument parser, validates SFS numbers, addresses and dates as
# they are read, and dispatches to the command functions in commands.py.

import argparse
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from sfs_parser import patterns
from sfs_parser.address import Address
from sfs_parser.commands import run_export, run_fetch, run_lookup, run_parse
from sfs_parser.settings import Settings, load_settings

Command = Callable[[argparse.Namespace, Settings, date], int]

COMMANDS: dict[str, Command] = {
    "fetch": run_fetch,
    "parse": run_parse,
    "lookup": run_lookup,
    "export": run_export,
}


def sfs_number(value: str) -> str:
    """Validate an SFS number argument.

    Args:
        value: The argument as typed, e.g. '2010:800'.

    Returns:
        The value unchanged.

    Raises:
        argparse.ArgumentTypeError: If it is not of the form 'YYYY:NNN'.
    """
    if patterns.SFS_ARGUMENT.match(value) is None:
        raise argparse.ArgumentTypeError(f"not an SFS number: {value!r}, expected e.g. 2010:800")
    return value


def address(value: str) -> Address:
    """Parse an address argument.

    Args:
        value: The argument as typed, e.g. '5 kap. 12 §'.

    Returns:
        The parsed address.

    Raises:
        argparse.ArgumentTypeError: If it is not an address.
    """
    try:
        return Address.parse(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def iso_date(value: str) -> date:
    """Parse a date argument.

    Args:
        value: The argument as typed, e.g. '2028-07-01'.

    Returns:
        The date.

    Raises:
        argparse.ArgumentTypeError: If it is not an ISO date.
    """
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not a date: {value!r}, expected YYYY-MM-DD") from error


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with its four subcommands.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser(
        prog="sfs-parser",
        description="Parse consolidated Swedish statute text from riksdagen's open data.",
    )
    parser.add_argument(
        "--cache-dir", type=Path, help="where statute texts are cached (default: data/sfs)"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="download a statute's current text into the cache")
    fetch.add_argument("sfs", type=sfs_number, help="SFS number, e.g. 2010:800")

    parse = commands.add_parser("parse", help="parse a statute and check every invariant")
    parse.add_argument("sfs", type=sfs_number, help="SFS number, e.g. 2010:800")

    lookup = commands.add_parser("lookup", help="show the wording of a paragraph on a date")
    lookup.add_argument("sfs", type=sfs_number, help="SFS number, e.g. 2010:800")
    lookup.add_argument("address", type=address, help="e.g. '5 kap. 12 §', or '12 §'")
    lookup.add_argument("--date", type=iso_date, help="YYYY-MM-DD (default: today)")

    export = commands.add_parser("export", help="write one row per wording to a file")
    export.add_argument("sfs", type=sfs_number, help="SFS number, e.g. 2010:800")
    export.add_argument("--format", choices=["jsonl", "parquet"], default="jsonl")
    export.add_argument("--output", type=Path, help="output file (default: exports/sfs-....)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments without the program name; ``sys.argv[1:]`` when None.

    Returns:
        The process exit code.
    """
    args = build_parser().parse_args(argv)
    settings = load_settings()
    if args.cache_dir is not None:
        settings = settings.model_copy(update={"cache_dir": args.cache_dir})
    # The tool prints UTF-8 statute text; a Windows console may default to cp1252.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    today = datetime.now(tz=UTC).astimezone().date()
    try:
        return COMMANDS[args.command](args, settings, today)
    except (httpx.HTTPError, ValueError) as error:
        print(f"sfs-parser: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
