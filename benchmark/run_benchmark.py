# Run the benchmark on the pinned corpus: ground truth and invariants for
# skollagen, invariants for all six statutes. With --current, fetch today's text
# of the six statutes and run the invariants alone. Prints Markdown and exits
# non-zero if any check fails or any statute violates an invariant.

import argparse
import asyncio
import sys
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from benchmark.corpus import load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry
from benchmark.current import fetch_current
from benchmark.ground_truth_checks import check_absent, check_provision, check_structure
from benchmark.report import failure_list, ground_truth_table, statute_table
from benchmark.statute_summary import StatuteSummary
from benchmark.tally import Tally
from sfs_parser import Statute, parse_statute
from sfs_parser.invariants import (
    all_violations,
    back_matter_in_provisions,
    headings_in_text,
    markers_in_text,
    missing_chapters,
    missing_headings,
    missing_paragraphs,
    paragraphs_in_text,
    repealed_in_force,
    unread_acts,
    version_clashes,
)
from sfs_parser.settings import load_settings

BENCHMARK_DIR = Path(__file__).parent


def load_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping.

    Args:
        path: The file to read.

    Returns:
        The parsed mapping.
    """
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data


def summarise(entry: CorpusEntry, statute: Statute, dates: list[date]) -> StatuteSummary:
    """Count what was parsed and run the invariants on one statute.

    Args:
        entry: The statute's manifest entry.
        statute: The parsed statute.
        dates: The dates the date-dependent invariants are tested on.

    Returns:
        The statute's row in the summary table.
    """
    addresses = Counter((p.chapter, p.paragraph) for p in statute.provisions)
    return StatuteSummary(
        short_title=entry.short_title,
        sfs_number=statute.sfs_number,
        amended_through=statute.amended_through,
        chapters=len(statute.chapters),
        provisions=len(statute.provisions),
        multi_wording=sum(1 for count in addresses.values() if count > 1),
        repealed=sum(1 for p in statute.provisions if p.repealed_by),
        violations=all_violations(statute, dates),
    )


def check_ground_truth(
    statute: Statute, truth: dict[str, Any], dates: list[date]
) -> tuple[Tally, Tally]:
    """Run the ground-truth checks and the invariant checks on one statute.

    Args:
        statute: The parsed ground-truth statute.
        truth: The parsed ground_truth.yaml.
        dates: The dates the date-dependent invariants are tested on.

    Returns:
        The ground-truth tally and the invariant tally.
    """
    ground_truth = Tally()
    check_structure(statute, truth["statute"], ground_truth)
    for case in truth["provisions"]:
        check_provision(statute, case, ground_truth)
    check_absent(statute, truth["absent"], ground_truth)

    invariants = Tally()
    for chapter, missing in missing_paragraphs(statute).items():
        invariants.check(not missing, f"{chapter} kap. missing §§ {missing}")
    for when in dates:
        clashes = version_clashes(statute, [when])
        invariants.check(not clashes, f"{len(clashes)} clash(es), e.g. {clashes[:3]}")
    for when in dates:
        repealed = repealed_in_force(statute, [when])
        invariants.check(not repealed, f"repealed but in force: {repealed[:3]}")
    absorbed = back_matter_in_provisions(statute)
    invariants.check(not absorbed, f"back matter read into {absorbed}")
    headed = headings_in_text(statute)
    invariants.check(not headed, f"headings read into {headed[:3]}")
    headless = missing_headings(statute)
    invariants.check(not headless, f"headings missing from {headless[:3]}")
    holding = paragraphs_in_text(statute)
    invariants.check(not holding, f"paragraphs read into others: {holding[:3]}")
    lost = missing_chapters(statute)
    invariants.check(not lost, f"missing chapters: {lost[:3]}")
    marked = markers_in_text(statute)
    invariants.check(not marked, f"markers left in {marked[:3]}")
    unread = unread_acts(statute)
    invariants.check(not unread, f"acts not read: {unread[:3]}")
    return ground_truth, invariants


def violation_list(rows: list[StatuteSummary]) -> list[str]:
    """List every invariant violation in the summary rows, one line each.

    Args:
        rows: One summary per statute.

    Returns:
        Lines such as 'skollagen: clashes: 2028-07-01: 5 kap. 12 §'.
    """
    return [
        f"{row.short_title}: {name.lower()}: {item}"
        for row in rows
        for name, violations in row.violations.items()
        for item in violations
    ]


def print_invariants(rows: list[StatuteSummary], dates: list[date], failures: list[str]) -> None:
    """Print the invariant table, the dates it used and the failures.

    Args:
        rows: One summary per statute.
        dates: The dates the date-dependent invariants were tested on.
        failures: Every failure to list.
    """
    print(statute_table(rows))
    print(f"\nDates tested for clashes and repeals: {', '.join(d.isoformat() for d in dates)}.")
    print("\n## Failures\n")
    print(failure_list(failures))


def run(corpus: list[CorpusEntry], truth: dict[str, Any], config: dict[str, Any]) -> int:
    """Run the benchmark on the pinned corpus and print the report.

    Args:
        corpus: The pinned statutes.
        truth: The parsed ground_truth.yaml.
        config: The parsed benchmark.yaml.

    Returns:
        Process exit code: 0 when everything passed, 1 otherwise.
    """
    dates = [date.fromisoformat(value) for value in config["probe_dates"]]
    rows: list[StatuteSummary] = []
    tallies: tuple[Tally, Tally] | None = None

    for entry in corpus:
        statute = parse_statute(read_pinned(entry))
        rows.append(summarise(entry, statute, dates))
        if entry.sfs_number == config["ground_truth_statute"]:
            tallies = check_ground_truth(statute, truth, dates)

    if tallies is None:
        raise ValueError("The ground-truth statute is not in the corpus")
    ground_truth, invariants = tallies
    failures = ground_truth.failures + invariants.failures + violation_list(rows)

    print("## Ground truth: skollagen (2010:800)\n")
    print(ground_truth_table(ground_truth, invariants))
    print("\n## Invariants over every provision\n")
    print_invariants(rows, dates, failures)
    return 1 if failures else 0


def run_current(corpus: list[CorpusEntry], config: dict[str, Any], today: date) -> int:
    """Fetch today's text of every statute, run the invariants and print the report.

    The ground truth describes one pinned consolidation, so only the invariants
    run here. Today is tested along with the configured dates.

    Args:
        corpus: The pinned statutes, used for their SFS numbers and short titles.
        config: The parsed benchmark.yaml.
        today: The date of the run.

    Returns:
        Process exit code: 0 when no invariant is violated, 1 otherwise.
    """
    dates = [today] + [date.fromisoformat(value) for value in config["probe_dates"]]
    texts = asyncio.run(fetch_current(corpus, load_settings()))
    rows = [
        summarise(entry, parse_statute(text), dates)
        for entry, text in zip(corpus, texts, strict=True)
    ]
    print(f"## Current text, fetched {today.isoformat()}\n")
    print_invariants(rows, dates, violation_list(rows))
    return 1 if violation_list(rows) else 0


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Run the sfs-parser benchmark")
    parser.add_argument("--config", type=Path, default=BENCHMARK_DIR / "benchmark.yaml")
    parser.add_argument("--ground-truth", type=Path, default=BENCHMARK_DIR / "ground_truth.yaml")
    parser.add_argument(
        "--current",
        action="store_true",
        help="fetch today's text from riksdagen and run the invariants instead",
    )
    args = parser.parse_args()
    config = load_yaml(args.config)
    if args.current:
        today = datetime.now(tz=UTC).astimezone().date()
        sys.exit(run_current(load_manifest(), config, today))
    sys.exit(run(load_manifest(), load_yaml(args.ground_truth), config))


if __name__ == "__main__":
    main()
