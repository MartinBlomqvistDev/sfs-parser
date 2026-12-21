# Checks of a parsed statute against the ground truth in ground_truth.yaml: the
# chapter list, eight paragraphs in every wording, and addresses that must not
# exist. Each check records into a Tally.

from datetime import date
from typing import Any

from benchmark.tally import Tally
from sfs_parser import Statute


def check_structure(statute: Statute, expected: dict[str, Any], tally: Tally) -> None:
    """Check header fields and the chapter list against the ground truth.

    Args:
        statute: The parsed statute.
        expected: The ``statute`` block of the ground truth.
        tally: Tally to record results into.
    """
    tally.check(statute.sfs_number == expected["sfs_number"], "sfs_number")
    tally.check(
        statute.title.startswith(expected["title_startswith"]),
        f"title starts with {expected['title_startswith']!r}, got {statute.title!r}",
    )
    tally.check(
        statute.amended_through == expected["amended_through"],
        f"amended_through {expected['amended_through']}, got {statute.amended_through}",
    )
    found = statute.chapter_designations
    tally.check(
        len(found) == expected["chapter_count"],
        f"chapter count {expected['chapter_count']}, got {len(found)}",
    )
    expected_chapters = expected["expected_chapters"]
    missing = [c for c in expected_chapters if c not in found]
    extra = [c for c in found if c not in expected_chapters]
    tally.check(
        found == expected_chapters,
        f"chapter designations: missing {missing}, unexpected {extra}",
    )
    for chapter in expected["repealed_chapters"]:
        empty = not [p for p in statute.provisions if p.chapter == chapter]
        tally.check(chapter in found and empty, f"repealed {chapter} kap. present, no provisions")


def check_provision(statute: Statute, case: dict[str, Any], tally: Tally) -> None:
    """Check one paragraph of the ground truth in all its wordings.

    Args:
        statute: The parsed statute.
        case: One entry of the ``provisions`` block of the ground truth.
        tally: Tally to record results into.
    """
    label = case["id"]
    wordings = statute.find(case["chapter"], case["paragraph"])
    if not tally.check(bool(wordings), f"{label}: provision found"):
        return

    tally.check(
        len(wordings) == case["wordings"],
        f"{label}: {case['wordings']} wording(s), got {len(wordings)}",
    )
    headings = [w.heading for w in wordings]
    tally.check(
        all(heading == case["heading"] for heading in headings),
        f"{label}: heading {case['heading']!r}, got {headings}",
    )
    amendments = [w.amended_by for w in wordings]
    tally.check(
        amendments == case["amended_by"],
        f"{label}: amended_by {case['amended_by']}, got {amendments}",
    )
    if "valid_until" in case:
        expected_until = date.fromisoformat(case["valid_until"])
        tally.check(
            wordings[0].valid_until == expected_until,
            f"{label}: first wording valid_until {expected_until}, got {wordings[0].valid_until}",
        )
    if "valid_from" in case:
        expected_from = date.fromisoformat(case["valid_from"])
        tally.check(
            wordings[-1].valid_from == expected_from,
            f"{label}: last wording valid_from {expected_from}, got {wordings[-1].valid_from}",
        )
    for index, phrase in enumerate(case["must_contain"]):
        target = wordings[min(index, len(wordings) - 1)]
        tally.check(
            phrase in target.flat_text,
            f"{label}: wording {index} must contain {phrase[:50]!r}",
        )


def check_absent(statute: Statute, cases: list[dict[str, Any]], tally: Tally) -> None:
    """Check that addresses which do not exist are not invented.

    Args:
        statute: The parsed statute.
        cases: The ``absent`` block of the ground truth.
        tally: Tally to record results into.
    """
    for case in cases:
        tally.check(
            not statute.find(case["chapter"], case["paragraph"]),
            f"absent: {case['chapter']} kap. {case['paragraph']} § must not exist",
        )
