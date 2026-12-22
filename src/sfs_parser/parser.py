# Structural parser for consolidated SFS text from riksdagen's document API. The
# hard part is that neither chapter headings nor paragraph starts can be found by
# pattern alone, because cross-references wrap onto the start of a line. Two
# structural signals separate them: a real marker opens a new block, and chapter
# numbers increase through the document.

import re
from datetime import date

from sfs_parser import patterns
from sfs_parser.chapter import Chapter
from sfs_parser.chapter_start import ChapterStart
from sfs_parser.provision import Provision
from sfs_parser.section_heading import SectionHeading
from sfs_parser.statute import Statute

# A chapter title that ends this way is a cross-reference fragment, not a heading.
_CROSS_REFERENCE_ENDINGS = (",", " eller", " och", " samt")

# The most lines a chapter title runs over.
_LONGEST_CHAPTER_TITLE = 4


def chapter_sort_key(designation: str) -> tuple[int, str]:
    """Return a sortable key for a chapter designation.

    Orders '6' before '6 a' before '7', which is the order they appear in the
    statute and the order the monotonicity filter relies on.

    Args:
        designation: Chapter designation as printed, e.g. '5' or '6 a'.

    Returns:
        A (number, letter) tuple; the letter is empty for an unlettered chapter.
    """
    parts = designation.split()
    return int(parts[0]), parts[1] if len(parts) > 1 else ""


def _is_cross_reference_title(title: str) -> bool:
    """Return True if a chapter title is really a wrapped cross-reference.

    Args:
        title: The text following 'N kap.' on the candidate line.

    Returns:
        True when the title is empty, carries a section sign or trails into a list.
    """
    if not title:
        return True
    if "§" in title:
        return True
    return title.endswith(_CROSS_REFERENCE_ENDINGS)


def _blank_before(lines: list[str], index: int) -> bool:
    """Return True if the line at ``index`` opens a new block.

    A chapter or section heading's validity marker counts as an opener, because
    it stands directly above the heading it applies to with no blank line between.

    Args:
        lines: All lines of the document.
        index: Index of the line to test.

    Returns:
        True when the previous line is blank or a heading marker, or the line is
        the first in the document.
    """
    if index == 0:
        return True
    previous = lines[index - 1].strip()
    if not previous:
        return True
    return _is_heading_marker(previous)


def _is_heading_marker(line: str) -> bool:
    """Return True if a stripped line is a chapter or section heading's validity marker.

    Args:
        line: The line, stripped.

    Returns:
        True for '/Kapitlet ...' and '/Rubriken ...' marker lines.
    """
    return bool(
        patterns.CHAPTER_VALIDITY.match(line)
        or patterns.HEADING_VALIDITY.match(line)
        or patterns.UNDETERMINED_HEADING.match(line)
    )


def find_chapter_starts(lines: list[str]) -> list[ChapterStart]:
    """Locate real chapter headings, rejecting wrapped cross-references.

    A candidate must open a new block, its designation must sort after every
    chapter already accepted, and its title must not read as a cross-reference
    fragment. A heading whose title wraps onto a second line is joined first.

    One exception to the order: a chapter can be re-issued. In skollagen as
    amended through SFS 2026:1636, the old 26 a kap. stops applying on
    2027-07-01 and a new 26 a kap. with other content enters into force that day.
    A designation equal to the last one is accepted when a marker says the new
    chapter enters into force.

    Args:
        lines: All lines of the document.

    Returns:
        ChapterStart entries in document order.
    """
    starts: list[ChapterStart] = []
    highest_so_far = (0, "")

    for index, line in enumerate(lines):
        match = patterns.CHAPTER.match(line)
        if match is None:
            continue
        if not _blank_before(lines, index):
            continue

        designation = match.group(1)
        key = chapter_sort_key(designation)
        start = _dated_chapter(lines, index, designation, _chapter_title(lines, index, match))
        enters_force = start.valid_from is not None or start.entry_undetermined
        is_reissue = key == highest_so_far and enters_force
        if key <= highest_so_far and not is_reissue:
            continue

        if _is_cross_reference_title(start.title):
            continue

        starts.append(start)
        highest_so_far = key

    return starts


def _chapter_title(lines: list[str], index: int, match: re.Match[str]) -> str:
    """Return a chapter heading's title, joined when it wraps.

    The title is joined before it is tested, because its first line often ends in
    'och' or a comma, which is also how a cross-reference fragment ends. The longest
    title found, offentlighets- och sekretesslagen 33 kap., runs over four lines.

    Args:
        lines: All lines of the document.
        index: Line index of the chapter heading.
        match: The heading's match, whose second group is the title's first line.

    Returns:
        The title. A longer block is not a heading, and gives only its first line.
    """
    title = [match.group(2).strip()]
    for line in lines[index + 1 :]:
        if not line.strip() or patterns.PARAGRAPH.match(line):
            break
        title.append(line.strip())
        if len(title) > _LONGEST_CHAPTER_TITLE:
            return title[0]
    return " ".join(title)


def _enters_force(phrase: str, letter: str | None) -> bool:
    """Return True if a validity marker says something enters into force.

    Args:
        phrase: The marker's wording, e.g. 'Träder i kraft' or 'upphör att gälla'.
        letter: 'I' or 'U' when the marker prints one, otherwise empty or None.

    Returns:
        True for an entry into force, False for a wording that stops applying.
    """
    return letter == "I" or phrase.lower() == "träder i kraft"


def _dated_chapter(lines: list[str], index: int, designation: str, title: str) -> ChapterStart:
    """Build a chapter start from its heading and the validity markers directly above it.

    A chapter is dated by '/Kapitlet ...' lines, and in some statutes by a
    '/Rubriken ...' line that dates its heading. Both stand on the lines directly
    above the heading, with no blank line between.

    Args:
        lines: All lines of the document.
        index: Line index of the chapter heading.
        designation: The chapter's designation.
        title: The chapter's title.

    Returns:
        The chapter start, with every date and undetermined change its markers name.
    """
    start = ChapterStart(index, designation, title, None, None)
    cursor = index - 1
    while cursor >= 0:
        line = lines[cursor].strip()
        marker = patterns.CHAPTER_VALIDITY.match(line) or patterns.HEADING_VALIDITY.match(line)
        undetermined = patterns.UNDETERMINED_HEADING.match(line)
        if marker:
            phrase, letter, iso = marker.groups()
            day = date.fromisoformat(iso)
            enters = _enters_force(phrase, letter)
            start = start._replace(valid_from=day) if enters else start._replace(valid_until=day)
        elif undetermined:
            enters = _enters_force(*undetermined.groups())
            start = (
                start._replace(entry_undetermined=True)
                if enters
                else start._replace(expiry_undetermined=True)
            )
        else:
            break
        cursor -= 1
    return start


def find_body_end(lines: list[str]) -> int:
    """Find where the numbered body of the statute ends.

    The body ends at the first block that opens with the 'Övergångsbestämmelser'
    heading or an annex heading. Without this, the last paragraph of the statute
    absorbs every transitional provision and annex, and takes its amending act
    from whichever of them comes last.

    Args:
        lines: All lines of the document.

    Returns:
        Line index one past the body: the back-matter heading, or the number of
        lines when the statute has no back matter.
    """
    for index, line in enumerate(lines):
        is_heading = patterns.TRANSITIONAL_HEADING.match(line) or patterns.ANNEX_HEADING.match(line)
        if is_heading and _blank_before(lines, index):
            return index
    return len(lines)


def find_paragraph_starts(lines: list[str], begin: int, end: int) -> list[tuple[int, str]]:
    """Locate real paragraph markers inside one chapter's line range.

    Args:
        lines: All lines of the document.
        begin: First line index of the chapter body.
        end: Line index one past the chapter body.

    Returns:
        Tuples of (line index, paragraph designation) in document order.
    """
    starts: list[tuple[int, str]] = []
    for index in range(begin, min(end, len(lines))):
        match = patterns.PARAGRAPH.match(lines[index])
        if match is None:
            continue
        if not _blank_before(lines, index):
            continue
        starts.append((index, match.group(1)))
    return starts


def _parse_validity(markers: str) -> tuple[date | None, date | None]:
    """Extract the in-force interval from a provision's raw text.

    Markers prefixed with 'Rubriken' date the section heading rather than the
    provision and are ignored here.

    Args:
        markers: The markers that open the provision.

    Returns:
        A (valid_from, valid_until) pair, either of which may be None.
    """
    valid_from: date | None = None
    valid_until: date | None = None
    for rubrik, phrase, letter, iso, _act in patterns.VALIDITY.findall(markers):
        if rubrik:
            continue
        parsed = date.fromisoformat(iso)
        if _enters_force(phrase, letter):
            valid_from = parsed
        else:
            valid_until = parsed

    renumber = patterns.RENUMBER.search(markers)
    if renumber is not None and valid_until is None:
        valid_until = date.fromisoformat(renumber.group(2))

    return valid_from, valid_until


def _parse_renumbering(markers: str, text: str) -> tuple[str | None, str | None]:
    """Return the address this paragraph is renumbered to and the act that moved it.

    A move still to come is a marker with a date. A move that has taken effect is
    a sentence that names the act, and is all that is left at the old address.

    Args:
        markers: The markers that open the provision.
        text: The provision text with validity markers stripped.

    Returns:
        The new address, e.g. '12 kap. 7 c §', and the act, e.g. '2026:1198'. The
        act is None for a move still to come, and both are None without a move.
    """
    coming = patterns.RENUMBER.search(markers)
    if coming:
        return coming.group(1).strip(), None
    done = patterns.RENUMBERED.match(text)
    return (" ".join(done.group(1).split()), done.group(2)) if done else (None, None)


def _parse_undetermined(markers: str) -> tuple[bool, bool]:
    """Read which changes of this wording wait for a date the government has yet to set.

    Args:
        markers: The markers that open the provision.

    Returns:
        A (entry, expiry) pair: whether the wording enters into force, and whether it
        stops applying, 'den dag som regeringen bestämmer'.
    """
    enters = [
        _enters_force(phrase, letter) for phrase, letter in patterns.UNDETERMINED.findall(markers)
    ]
    return True in enters, False in enters


def _parse_repeal(text: str) -> str | None:
    """Return the SFS number that repealed this paragraph, if it is repealed.

    Args:
        text: The provision text with validity markers stripped, so that it opens
            with the paragraph designation.

    Returns:
        An SFS number such as '2015:73', or None when the paragraph still exists.
    """
    match = patterns.REPEALED.match(text)
    return match.group(1) if match else None


def _parse_amendment(block: str) -> tuple[str | None, str]:
    """Extract the act that produced this wording.

    Takes the last match, because a provision may cite other statutes before
    naming its own amending act at the end.

    Args:
        block: The provision text.

    Returns:
        An SFS number such as '2026:1198', or None if the provision is original,
        and the kind of act, 'lag' or 'förordning'.
    """
    matches = patterns.AMENDMENT.findall(block)
    if not matches:
        return None, "lag"
    kind, number = matches[-1]
    return number, kind.lower()


def _opening_markers(block: str) -> str:
    """Return the designation and the validity markers that open a provision.

    Args:
        block: The raw provision text.

    Returns:
        The opening, e.g. '12 § /Upphör att gälla U:2028-07-01/'.
    """
    match = patterns.OPENING_MARKERS.match(block)
    return match.group() if match else ""


def _clean_text(block: str) -> str:
    """Strip the opening validity markers and repair the line break they leave behind.

    Removing a marker from '12 § /Upphör att gälla U:2028-07-01/' leaves the
    paragraph designation on its own line, which would make every amended
    provision quote differently from an unamended one. The designation is
    rejoined with the first line of body text.

    Args:
        block: The raw provision text.

    Returns:
        The text with markers removed and the opening line repaired.
    """
    opening = _opening_markers(block)
    rest = block[len(opening) :]
    for marker in (patterns.VALIDITY, patterns.RENUMBER, patterns.UNDETERMINED):
        opening = marker.sub("", opening)
    without_markers = opening.strip() + rest
    lines = [line.rstrip() for line in without_markers.split("\n")]

    while len(lines) > 1 and patterns.DANGLING_DESIGNATION.match(lines[0]):
        remainder = lines[1].lstrip()
        if not remainder:
            del lines[1]
            continue
        lines[0] = f"{lines[0].rstrip()} {remainder}"
        del lines[1]

    return "\n".join(lines).strip()


def _has_marker_above(lines: list[str], index: int) -> bool:
    """Return True if the line above ``index`` is a validity marker for a heading.

    Most headings are dated by a '/Rubriken ...' line. Some are dated by a bare
    '/Träder i kraft I:date/' line instead, as in socialtjänstlagen 34 kap. A
    bare marker only counts when it stands alone in its own block; the same
    marker directly under a paragraph marker dates that paragraph.

    Args:
        lines: All lines of the document.
        index: Index of the heading line.

    Returns:
        True when the line above is a heading's validity marker.
    """
    if index == 0:
        return False
    above = lines[index - 1].strip()
    if _is_heading_marker(above):
        return True
    is_bare_marker = patterns.VALIDITY.fullmatch(above) is not None
    return is_bare_marker and (index < 2 or not lines[index - 2].strip())


def _reads_as_heading(text: str) -> bool:
    """Return True if a block of text has the shape of a heading.

    A heading opens with a capital letter and does not end like a sentence or a
    list item, unless the full stop belongs to 'm.m.' or 'm.fl.' A block that names
    its amending act is law that lacks its full stop. A paragraph marker opens with
    a digit and a validity marker with a slash, so neither passes.

    Args:
        text: The block, with its lines joined.

    Returns:
        True when the text can be a heading.
    """
    if not text[:1].isupper() or patterns.CLOSING_ACT.search(text):
        return False
    if patterns.CLOSING_ABBREVIATION.search(text):
        return patterns.SENTENCE_BREAK.search(text) is None
    return not text.endswith((".", ",", ":"))


def _opens_heading(lines: list[str], index: int) -> bool:
    """Return True if a heading can start on this line.

    Args:
        lines: All lines of the document.
        index: Index of the line, which must not be the first of the document.

    Returns:
        True after a blank line, a heading's validity marker or a finished sentence.
    """
    above = lines[index - 1].strip()
    return not above or above.endswith(".") or _has_marker_above(lines, index)


def _dated_heading(lines: list[str], index: int, text: str) -> SectionHeading:
    """Build a section heading from its text and the validity marker directly above it.

    Args:
        lines: All lines of the document.
        index: Index of the heading's first line.
        text: The heading, with its lines joined.

    Returns:
        The heading, dated when it has a marker.
    """
    heading = SectionHeading(text)
    if not _has_marker_above(lines, index):
        return heading
    above = lines[index - 1].strip()
    undetermined = patterns.UNDETERMINED_HEADING.match(above)
    if undetermined:
        enters = _enters_force(*undetermined.groups())
        return heading._replace(entry_undetermined=enters, expiry_undetermined=not enters)
    marker = patterns.VALIDITY.match(above)
    if marker is None:
        return heading
    _, phrase, letter, iso, _ = marker.groups()
    day = date.fromisoformat(iso)
    if _enters_force(phrase, letter):
        return heading._replace(valid_from=day)
    return heading._replace(valid_until=day)


def _headings_above(
    lines: list[str], boundary: int, floor: int
) -> tuple[int, list[SectionHeading]]:
    """Find the headings directly above a paragraph marker or a chapter's end.

    A heading is one or more lines that open a block. Riksdagen's text leaves out
    the blank line in a few places, as above 'Sammansättning' in skollagen 27 kap.,
    so a heading may also start directly under a finished sentence.

    Headings can stack: a heading that stops applying, the one that replaces it
    and a subheading can all stand above one paragraph, each under its own
    '/Rubriken ...' marker. The whole stack belongs to what follows it, not to the
    text of the paragraph above it.

    Args:
        lines: All lines of the document.
        boundary: Line index of the paragraph marker, or one past the chapter.
        floor: Line index at or below which not to scan, normally the chapter start.

    Returns:
        The line index where the stack begins, which is ``boundary`` when there is
        no heading, and the headings in document order.
    """
    top = boundary
    headings: list[SectionHeading] = []
    cursor = boundary - 1
    while True:
        while cursor > floor and not lines[cursor].strip():
            cursor -= 1
        first = cursor
        while first > floor and not _opens_heading(lines, first):
            first -= 1
        # A block that reaches the floor is the chapter's own heading.
        if first <= floor:
            return top, headings[::-1]
        heading = " ".join(line.strip() for line in lines[first : cursor + 1])
        if not _reads_as_heading(heading):
            return top, headings[::-1]
        headings.append(_dated_heading(lines, first, heading))
        top = first - 1 if _has_marker_above(lines, first) else first
        cursor = top - 1


def _parse_chapter(lines: list[str], start: ChapterStart, end: int) -> list[Provision]:
    """Parse every provision inside one chapter's line range.

    Args:
        lines: All lines of the document.
        start: The chapter's heading and any chapter-level validity.
        end: Line index one past the chapter body.

    Returns:
        The chapter's provisions in document order.
    """
    provisions: list[Provision] = []
    paragraph_starts = find_paragraph_starts(lines, start.line + 1, end)
    # Each paragraph's text ends where the headings of the next paragraph begin. The
    # last one ends above a division heading that introduces the next chapter.
    headings = [_headings_above(lines, index, start.line) for index, _ in paragraph_starts]
    headings_so_far: list[SectionHeading] = []

    for offset, (paragraph_index, designation) in enumerate(paragraph_starts):
        is_final = offset + 1 == len(paragraph_starts)
        body_end = (
            _headings_above(lines, end, paragraph_index)[0] if is_final else headings[offset + 1][0]
        )
        block = "\n".join(lines[paragraph_index:body_end])
        markers = _opening_markers(block)
        valid_from, valid_until = _parse_validity(markers)
        entry_undetermined, expiry_undetermined = _parse_undetermined(markers)
        # A chapter-level interval applies to any paragraph that does not set its own.
        valid_from = valid_from or start.valid_from
        valid_until = valid_until or start.valid_until
        entry_undetermined = entry_undetermined or start.entry_undetermined
        expiry_undetermined = expiry_undetermined or start.expiry_undetermined

        # A heading covers every paragraph below it until the next one, so the wording
        # sits under the last heading so far that is in force when it begins to apply.
        headings_so_far += headings[offset][1]
        heading = next(
            (
                heading.text
                for heading in reversed(headings_so_far)
                if heading.covers(valid_from, entry_undetermined)
            ),
            None,
        )

        text = _clean_text(block)
        renumbered_to, renumbered_by = _parse_renumbering(markers, text)
        amended_by, amended_by_kind = _parse_amendment(block)
        provisions.append(
            Provision(
                chapter=start.designation,
                chapter_title=start.title,
                paragraph=designation,
                heading=heading,
                text=text,
                amended_by=amended_by,
                amended_by_kind=amended_by_kind,
                repealed_by=_parse_repeal(text),
                renumbered_to=renumbered_to,
                renumbered_by=renumbered_by,
                entry_undetermined=entry_undetermined,
                expiry_undetermined=expiry_undetermined,
                valid_from=valid_from,
                valid_until=valid_until,
            )
        )
    return provisions


def _header_end(lines: list[str]) -> int:
    """Return the last line of the document's header block.

    Without chapters the body starts right after the header, whose last line,
    'Källa: Regeringskansliet / Lagrummet', would otherwise read as the heading of
    1 §.

    Args:
        lines: All lines of the document.

    Returns:
        Index of the last header line.
    """
    index = next(i for i, line in enumerate(lines) if patterns.HEADER_FIELD.match(line))
    while index + 1 < len(lines) and lines[index + 1].strip():
        index += 1
    return index


def _normalise(text: str) -> str:
    """Rewrite the ways riksdagen prints the same layout into one form.

    The layout rules assume LF line endings, ordinary spaces and a section sign
    directly after the paragraph number. No line is added or removed.

    Args:
        text: The document as served.

    Returns:
        The document in the one form the layout rules read.
    """
    text = text.replace("\r\n", "\n").replace("\u00a0", " ")
    return patterns.SPLIT_PARAGRAPH.sub(r"\1 § \2\n", text)


def parse_statute(text: str) -> Statute:
    """Parse consolidated SFS text into a Statute of citable provisions.

    Args:
        text: The full document as returned by
            ``data.riksdagen.se/dokument/sfs-YYYY-NNN.text``.

    Returns:
        A Statute whose provisions carry chapter, paragraph, amending act and
        validity interval.

    Raises:
        ValueError: If the text carries no 'SFS nr:' header line.
    """
    text = _normalise(text)
    lines = text.split("\n")

    sfs_match = patterns.SFS_NUMBER.search(text)
    if sfs_match is None:
        raise ValueError("Not an SFS document: no 'SFS nr:' header line found")
    sfs_number = sfs_match.group(1)

    amended_match = patterns.AMENDED_THROUGH.search(text)
    amended_through = amended_match.group(1) if amended_match else None

    title = next((line.strip() for line in lines if line.strip()), sfs_number)

    body_end = find_body_end(lines)
    chapter_starts = find_chapter_starts(lines[:body_end])
    if not chapter_starts:
        # Many statutes have no chapters: förvaltningslagen (2017:900) has 49
        # paragraphs and no chapter heading. The whole body becomes one implicit
        # chapter so such documents are not parsed as empty.
        chapter_starts = [ChapterStart(_header_end(lines), "", "", None, None)]

    chapters = [
        Chapter(
            designation=start.designation,
            title=start.title,
            line=start.line,
            valid_from=start.valid_from,
            valid_until=start.valid_until,
            entry_undetermined=start.entry_undetermined,
            expiry_undetermined=start.expiry_undetermined,
        )
        for start in chapter_starts
    ]
    provisions: list[Provision] = []
    for position, start in enumerate(chapter_starts):
        is_last = position + 1 == len(chapter_starts)
        end = body_end if is_last else chapter_starts[position + 1].line
        # A '/Kapitlet ...' or '/Rubriken ...' line above the next chapter heading
        # belongs to that heading, not to this chapter's last paragraph.
        if not is_last and _is_heading_marker(lines[end - 1].strip()):
            end -= 1
        provisions.extend(_parse_chapter(lines, start, end))

    return Statute(
        sfs_number=sfs_number,
        title=title,
        amended_through=amended_through,
        chapters=chapters,
        provisions=provisions,
    )
