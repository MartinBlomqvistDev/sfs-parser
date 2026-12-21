# Invariants that must hold over every provision of a parsed statute, whatever
# the statute is. They need no ground truth, so they run on any text riksdagen
# serves. Each returns a description of every violation, and an empty list means
# the invariant holds.

from collections import Counter, defaultdict
from datetime import date

from sfs_parser import patterns
from sfs_parser.parser import chapter_sort_key
from sfs_parser.statute import Statute


def _address(chapter: str, paragraph: str) -> str:
    """Format a provision address the way the statute prints it.

    Args:
        chapter: Chapter designation, empty for a statute without chapters.
        paragraph: Paragraph designation.

    Returns:
        For example '5 kap. 12 §', or '12 §' without a chapter.
    """
    return f"{chapter} kap. {paragraph} §" if chapter else f"{paragraph} §"


def _chapter_order(designation: str) -> tuple[int, str]:
    """Return a sort key that also accepts the empty designation of a chapterless statute.

    Args:
        designation: Chapter designation, possibly empty.

    Returns:
        The chapter's sort key, with the empty designation first.
    """
    return chapter_sort_key(designation) if designation else (0, "")


def missing_paragraphs(statute: Statute) -> dict[str, list[int]]:
    """List the paragraph numbers missing inside each chapter that has provisions.

    Args:
        statute: The parsed statute.

    Returns:
        Chapter designation to the numbers missing between its first and last
        paragraph, in chapter order. A chapter without gaps maps to an empty list.
    """
    numbers: dict[str, set[int]] = defaultdict(set)
    for provision in statute.provisions:
        numbers[provision.chapter].add(int(provision.paragraph.split()[0]))
    return {
        chapter: [n for n in range(min(present), max(present) + 1) if n not in present]
        for chapter, present in sorted(numbers.items(), key=_by_chapter)
    }


def _by_chapter(item: tuple[str, set[int]]) -> tuple[int, str]:
    """Return the sort key of a (chapter, numbers) item.

    Args:
        item: A chapter designation and its paragraph numbers.

    Returns:
        The chapter's sort key.
    """
    return _chapter_order(item[0])


def paragraph_gaps(statute: Statute) -> list[str]:
    """Find chapters with a missing paragraph number.

    A gap is the signature of a paragraph marker the parser failed to see. It is
    the silent failure: the provision is absent and nothing else says so.

    Args:
        statute: The parsed statute.

    Returns:
        One description per chapter with gaps, e.g. '5 kap.: missing §§ [9, 10]', or
        'missing §§ [9, 10]' for a statute without chapters.
    """
    return [
        f"{chapter} kap.: missing §§ {missing}" if chapter else f"missing §§ {missing}"
        for chapter, missing in missing_paragraphs(statute).items()
        if missing
    ]


def repealed_in_force(statute: Statute, dates: list[date]) -> list[str]:
    """Find provisions in force whose own text says they have been repealed.

    The test is looser than the parser's repeal rule: any paragraph opening with
    'Har upphävts' counts, whatever follows, so a repeal written in a form the
    parser does not know is caught here instead of being reported as law.

    Args:
        statute: The parsed statute.
        dates: The dates to test.

    Returns:
        One description per such provision and date, e.g. '2026-08-26: 7 kap. 11 a §'.
    """
    return [
        f"{when.isoformat()}: {_address(provision.chapter, provision.paragraph)}"
        for when in dates
        for provision in statute.in_force_on(when)
        if patterns.REPEAL_SENTENCE.match(provision.text)
    ]


def version_clashes(statute: Statute, dates: list[date]) -> list[str]:
    """Find addresses with more than one wording in force on the same date.

    Any clash means a citation of that address cannot say which wording it means.

    Args:
        statute: The parsed statute.
        dates: The dates to test.

    Returns:
        One description per clashing address and date, e.g. '2026-08-26: 5 kap. 12 §'.
    """
    clashes: list[str] = []
    for when in dates:
        live = Counter((p.chapter, p.paragraph) for p in statute.in_force_on(when))
        clashes.extend(
            f"{when.isoformat()}: {_address(chapter, paragraph)}"
            for (chapter, paragraph), count in live.items()
            if count > 1
        )
    return clashes
