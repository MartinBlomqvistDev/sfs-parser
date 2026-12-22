# The four commands of the command-line tool: fetch, parse, lookup and export.
# Each takes the parsed arguments and the settings, prints its result and
# returns the process exit code. Argument parsing lives in cli.py.

import argparse
import asyncio
from collections import Counter
from datetime import date
from pathlib import Path

from sfs_parser.address import Address
from sfs_parser.export import export_rows, write_jsonl, write_parquet
from sfs_parser.fetch import cached_text, document_url, fetch_to_cache
from sfs_parser.invariants import all_violations, change_dates
from sfs_parser.lookup import lookup_report
from sfs_parser.parser import parse_statute
from sfs_parser.settings import Settings
from sfs_parser.statute import Statute


def load_statute(sfs_number: str, settings: Settings) -> Statute:
    """Parse a statute from the cache, downloading it first if needed.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form.
        settings: Settings holding base URL, timeout and cache directory.

    Returns:
        The parsed statute.
    """
    return parse_statute(asyncio.run(cached_text(sfs_number, settings)))


def run_fetch(args: argparse.Namespace, settings: Settings, today: date) -> int:
    """Download a statute's current text into the cache, replacing any cached copy.

    Args:
        args: Parsed arguments with ``sfs``.
        settings: The settings.
        today: The date of the run; unused here.

    Returns:
        Exit code 0.
    """
    path = asyncio.run(fetch_to_cache(args.sfs, settings))
    statute = parse_statute(path.read_bytes().decode("utf-8"))
    print(f"Fetched {statute.title}, t.o.m. SFS {statute.amended_through}, to {path}")
    return 0


def run_parse(args: argparse.Namespace, settings: Settings, today: date) -> int:
    """Parse a statute and report its structure and every invariant.

    Args:
        args: Parsed arguments with ``sfs``.
        settings: The settings.
        today: The date of the run. The date-dependent invariants are tested on it
            and on every date a wording enters into force or stops applying.

    Returns:
        Exit code 0 when no invariant is violated, 1 when one is or when the text
        has no provisions at all.
    """
    statute = load_statute(args.sfs, settings)
    if not statute.provisions:
        print(f"No provisions found in {statute.title}: the parser does not read its layout.")
        return 1
    addresses = Counter((p.chapter, p.paragraph) for p in statute.provisions)
    multi = sum(1 for count in addresses.values() if count > 1)
    repealed = sum(1 for p in statute.provisions if p.repealed_by)
    print(f"{statute.title}, t.o.m. SFS {statute.amended_through}")
    print(
        f"{len(statute.chapters)} chapters, {len(statute.provisions)} provisions, "
        f"{multi} paragraphs with more than one wording, {repealed} repealed"
    )
    print(f"In force on {today.isoformat()}: {len(statute.in_force_on(today))} provisions")
    violations = all_violations(statute, sorted({today, *change_dates(statute)}))
    print("Invariants: " + ", ".join(f"{name.lower()} {len(v)}" for name, v in violations.items()))
    for name, found in violations.items():
        for item in found:
            print(f"  {name.lower()}: {item}")
    return 1 if any(violations.values()) else 0


def run_lookup(args: argparse.Namespace, settings: Settings, today: date) -> int:
    """Print the wording of one paragraph in force on a date.

    Args:
        args: Parsed arguments with ``sfs``, ``address`` and ``date``.
        settings: The settings.
        today: The date of the run, used when no date is given.

    Returns:
        Exit code 0 when the paragraph exists, 1 when it does not.
    """
    statute = load_statute(args.sfs, settings)
    address: Address = args.address
    when: date = args.date or today
    try:
        report = lookup_report(statute, address, when, today, document_url(args.sfs, settings))
    except LookupError as error:
        print(error)
        return 1
    print(report)
    return 0


def run_export(args: argparse.Namespace, settings: Settings, today: date) -> int:
    """Write every wording of a statute to a JSON Lines or Parquet file.

    Args:
        args: Parsed arguments with ``sfs``, ``format`` and ``output``.
        settings: The settings.
        today: The date of the run; unused here.

    Returns:
        Exit code 0.
    """
    statute = load_statute(args.sfs, settings)
    rows = export_rows(statute)
    default_name = f"sfs-{args.sfs.replace(':', '-')}.{args.format}"
    output: Path = args.output or Path("exports") / default_name
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.format == "parquet":
        write_parquet(rows, output)
    else:
        write_jsonl(rows, output)
    print(f"Wrote {len(rows)} wordings of {statute.title} to {output}")
    return 0
