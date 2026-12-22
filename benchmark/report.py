# Format benchmark results as Markdown, so the same text can be read in a
# terminal and pasted into RESULTS.md without editing the numbers by hand.

from benchmark.statute_summary import StatuteSummary
from benchmark.tally import Tally


def tally_line(name: str, tally: Tally) -> str:
    """Format one tally as a Markdown table row.

    Args:
        name: What the checks are.
        tally: The recorded checks.

    Returns:
        A row such as '| Ground truth | 59 | 59 |'.
    """
    return f"| {name} | {tally.passed} | {tally.total} |"


def ground_truth_table(ground_truth: Tally, invariants: Tally) -> str:
    """Format the skollagen checks as a Markdown table.

    Args:
        ground_truth: Checks against the ground truth.
        invariants: Invariant checks on the same statute.

    Returns:
        The table, with a total row.
    """
    passed = ground_truth.passed + invariants.passed
    total = ground_truth.total + invariants.total
    return "\n".join(
        [
            "| Checks | Passed | Total |",
            "|---|---:|---:|",
            tally_line("Ground truth", ground_truth),
            tally_line("Invariants", invariants),
            f"| **All** | **{passed}** | **{total}** |",
        ]
    )


def statute_table(rows: list[StatuteSummary]) -> str:
    """Format the per-statute summary as a Markdown table.

    Args:
        rows: One summary per statute.

    Returns:
        The table, with a total row.
    """
    names = list(rows[0].violations)
    header = [
        "Statute",
        "Consolidated through",
        "Chapters",
        "Provisions",
        "Several wordings",
        "Repealed",
    ]
    lines = [
        "| " + " | ".join(header + names) + " |",
        "|---|---|" + "---:|" * (len(header) - 2 + len(names)),
    ]
    for row in rows:
        cells = [
            f"{row.short_title} ({row.sfs_number})",
            str(row.amended_through),
            str(row.chapters),
            str(row.provisions),
            str(row.multi_wording),
            str(row.repealed),
        ]
        cells.extend(str(len(row.violations[name])) for name in names)
        lines.append("| " + " | ".join(cells) + " |")
    totals = ["**Total**", "", "", f"**{sum(r.provisions for r in rows)}**", "", ""]
    totals.extend(f"**{sum(len(r.violations[name]) for r in rows)}**" for name in names)
    lines.append("| " + " | ".join(totals) + " |")
    return "\n".join(lines)


def failure_list(failures: list[str]) -> str:
    """Format failures as a Markdown list, or say there are none.

    Args:
        failures: Descriptions of failed checks and invariant violations.

    Returns:
        A bullet list, or 'None.'.
    """
    if not failures:
        return "None."
    return "\n".join(f"- {failure}" for failure in failures)
