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


def missing_chapters(statute: Statute) -> list[str]:
    """Find chapter numbers missing between 1 and the last chapter.

    A chapter heading the parser does not see takes its paragraphs with it into
    the chapter before, where their numbers start over. A repealed chapter keeps
    its heading, so its number is not missing.

    Args:
        statute: The parsed statute.

    Returns:
        One description per missing chapter, e.g. '36 kap.'.
    """
    present = {_chapter_order(designation)[0] for designation in statute.chapter_designations}
    return [f"{n} kap." for n in range(1, max(present, default=0) + 1) if n not in present]


def paragraph_gaps(statute: Statute) -> list[str]:
    """Find chapters with a missing paragraph number.

    A gap usually means that the parser did not see a paragraph marker, so that
    paragraph is missing from the result. Nothing else in the output shows it.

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
    """Find provisions in force whose own text says they have been repealed or renumbered.

    The test is looser than the parser's rules: any paragraph whose opening
    sentence uses either verb and names an act counts, so a form the parser does
    not know is caught here instead of being reported as law.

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
        if patterns.VACATED_SENTENCE.match(provision.text)
    ]


def back_matter_in_provisions(statute: Statute) -> list[str]:
    """Find provisions whose text contains transitional provisions or an annex.

    The back matter of a statute is not a paragraph. A paragraph that absorbs
    it quotes text that is not its own, and can be given the wrong amending act
    or a repeal that does not concern it.

    Args:
        statute: The parsed statute.

    Returns:
        One description per such provision, e.g. '29 kap. 29 §'.
    """
    return [
        _address(provision.chapter, provision.paragraph)
        for provision in statute.provisions
        if patterns.BACK_MATTER_LINE.search(provision.text)
    ]


def headings_in_text(statute: Statute) -> list[str]:
    """Find provisions whose text ends with a section heading or holds a heading marker.

    A heading belongs above the paragraph it introduces. Read into the paragraph
    before it, the heading is quoted as if it were law. A paragraph ends with a
    full stop, a colon or a closing parenthesis and a heading does not, so the test
    needs no help from the headings the parser found. A sentence that repeals or
    renumbers the paragraph may lack its full stop and is let through. The test also
    looks for '/Rubriken' and '/Kapitlet' marker lines anywhere in the text, and for
    a last block of one line that ends in 'm.m.' or 'm.fl.', as some headings do.

    Args:
        statute: The parsed statute.

    Returns:
        One description per such provision, e.g. '5 kap. 11 §'.
    """
    found: list[str] = []
    for provision in statute.provisions:
        is_note = "\n" not in provision.text and patterns.VACATED_SENTENCE.match(provision.text)
        ends_as_heading = not is_note and not provision.text.endswith((".", ":", ")"))
        lines = [line.strip() for line in provision.text.split("\n")]
        has_marker = any(patterns.HEADING_MARKER_LINE.match(line) for line in lines)
        *_, before, last = ["", *lines]
        ends_in_abbreviation = (
            not before and last[:1].isupper() and patterns.CLOSING_ABBREVIATION.search(last)
        )
        if ends_as_heading or has_marker or ends_in_abbreviation:
            found.append(_address(provision.chapter, provision.paragraph))
    return found


def missing_headings(statute: Statute) -> list[str]:
    """Find provisions without a heading although an earlier one in the chapter has one.

    A section heading covers every paragraph below it until the next heading, so
    once a chapter has a heading no later paragraph can lack one. The exception is a
    chapter whose first headings have yet to begin, as in brottsbalken 26 kap. A
    provision is therefore compared only with those that begin no later than it does.

    Args:
        statute: The parsed statute.

    Returns:
        One description per such provision, e.g. '1 kap. 6 §'.
    """
    found: list[str] = []
    first_day_with_heading: dict[str, date] = {}
    for provision in statute.provisions:
        begins = date.max if provision.entry_undetermined else provision.valid_from or date.min
        earliest = first_day_with_heading.get(provision.chapter)
        if provision.heading:
            first_day_with_heading[provision.chapter] = min(begins, earliest or begins)
        elif earliest is not None and earliest <= begins:
            found.append(_address(provision.chapter, provision.paragraph))
    return found


def paragraphs_in_text(statute: Statute) -> list[str]:
    """Find provisions whose text holds the marker of another paragraph.

    A marker the parser does not recognise leaves its paragraph inside the one
    before it. The gap test misses this when the lost paragraph has a letter or is
    a second wording, since the numbers on either side are still there.

    Args:
        statute: The parsed statute.

    Returns:
        One description per marker, e.g. '10 kap. 16 § holds 16 a §'.
    """
    return [
        f"{_address(provision.chapter, provision.paragraph)} holds {designation} §"
        for provision in statute.provisions
        for designation in patterns.PARAGRAPH_IN_TEXT.findall(provision.text)
    ]


def markers_in_text(statute: Statute) -> list[str]:
    """Find provisions whose text still holds a validity marker.

    A marker that is quoted as law was not read, so the change it announces is
    missing from the provision's dates.

    Args:
        statute: The parsed statute.

    Returns:
        One description per such provision, e.g. '30 kap. 6 a §'.
    """
    return [
        _address(provision.chapter, provision.paragraph)
        for provision in statute.provisions
        if patterns.MARKER_IN_TEXT.search(provision.text)
    ]


def unread_acts(statute: Statute) -> list[str]:
    """Find provisions that end with an amending act the parser did not read.

    The test accepts any spacing and punctuation around the act, so it catches a
    printing the parser does not know. Without the act, the citation reads as if
    the wording were the original one.

    Args:
        statute: The parsed statute.

    Returns:
        One description per such provision, e.g. '3 kap. 10 § names 1991:677'.
    """
    found: list[str] = []
    for provision in statute.provisions:
        act = patterns.ACT_LAST_IN_TEXT.search(provision.text)
        known = (provision.amended_by, provision.repealed_by, provision.renumbered_by)
        if act and act.group(1) not in known:
            found.append(f"{_address(provision.chapter, provision.paragraph)} names {act.group(1)}")
    return found


def change_dates(statute: Statute) -> list[date]:
    """List every date on which some wording enters into force or stops applying.

    Args:
        statute: The parsed statute.

    Returns:
        The dates, in order.
    """
    dates = {day for p in statute.provisions for day in (p.valid_from, p.valid_until) if day}
    return sorted(dates)


def all_violations(statute: Statute, dates: list[date]) -> dict[str, list[str]]:
    """Run every invariant on one statute.

    Args:
        statute: The parsed statute.
        dates: The dates for the invariants that depend on a date.

    Returns:
        Invariant name to its violations, in a fixed order. Every list is empty
        when the statute passes.
    """
    return {
        "Missing chapters": missing_chapters(statute),
        "Gaps": paragraph_gaps(statute),
        "Clashes": version_clashes(statute, dates),
        "Repealed in force": repealed_in_force(statute, dates),
        "Back matter": back_matter_in_provisions(statute),
        "Headings in text": headings_in_text(statute),
        "Missing headings": missing_headings(statute),
        "Paragraphs in text": paragraphs_in_text(statute),
        "Markers in text": markers_in_text(statute),
        "Unread acts": unread_acts(statute),
    }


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
