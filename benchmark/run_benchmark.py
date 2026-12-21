# Run the benchmark on the pinned corpus: ground truth and invariants for
# skollagen, invariants for all six statutes. Prints the results as Markdown and
# exits non-zero if any check fails or any statute violates an invariant.

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from benchmark.corpus import load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry
from benchmark.ground_truth_checks import check_absent, check_provision, check_structure
from benchmark.report import failure_list, ground_truth_table, statute_table
from benchmark.statute_summary import StatuteSummary
from benchmark.tally import Tally
from sfs_parser import Statute, parse_statute
from sfs_parser.invariants import (
    all_violations,
    back_matter_in_provisions,
    missing_paragraphs,
    repealed_in_force,
    version_clashes,
)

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
        dates: Dates for the version invariant.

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
        dates: Dates for the version invariant.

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
    return ground_truth, invariants


def run(corpus: list[CorpusEntry], truth: dict[str, Any], config: dict[str, Any]) -> int:
    """Run the whole benchmark and print the report.

    Args:
        corpus: The pinned statutes.
        truth: The parsed ground_truth.yaml.
        config: The parsed benchmark.yaml.

    Returns:
        Process exit code: 0 when everything passed, 1 otherwise.
    """
    dates = [date.fromisoformat(value) for value in config["probe_dates"]]
    rows: list[StatuteSummary] = []
    failures: list[str] = []
    tallies: tuple[Tally, Tally] | None = None

    for entry in corpus:
        statute = parse_statute(read_pinned(entry))
        rows.append(summarise(entry, statute, dates))
        if entry.sfs_number == config["ground_truth_statute"]:
            tallies = check_ground_truth(statute, truth, dates)

    if tallies is None:
        raise ValueError("The ground-truth statute is not in the corpus")
    ground_truth, invariants = tallies
    failures.extend(ground_truth.failures + invariants.failures)
    for row in rows:
        for name, violations in row.violations.items():
            failures.extend(f"{row.short_title}: {name.lower()}: {item}" for item in violations)

    print("## Ground truth: skollagen (2010:800)\n")
    print(ground_truth_table(ground_truth, invariants))
    print("\n## Invariants over every provision\n")
    print(statute_table(rows))
    print(f"\nProbe dates for clashes: {', '.join(d.isoformat() for d in dates)}.")
    print("\n## Failures\n")
    print(failure_list(failures))
    return 1 if failures else 0


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Run the sfs-parser benchmark")
    parser.add_argument("--config", type=Path, default=BENCHMARK_DIR / "benchmark.yaml")
    parser.add_argument("--ground-truth", type=Path, default=BENCHMARK_DIR / "ground_truth.yaml")
    args = parser.parse_args()
    sys.exit(run(load_manifest(), load_yaml(args.ground_truth), load_yaml(args.config)))


if __name__ == "__main__":
    main()
