# Answer "what did this paragraph say on this date" from a parsed statute, as text
# for the command line. The answer quotes the wording verbatim, or says that no
# wording is in force. For a date in the past it adds a warning, because riksdagen
# removes a wording from the consolidation once it stops applying.

from datetime import date

from sfs_parser.address import Address
from sfs_parser.provision import Provision
from sfs_parser.statute import Statute

PAST_DATE_NOTE = (
    "Note: riksdagen removes a wording from the consolidated text once it stops applying, "
    "and seldom states when the present one began. For a date in the past, the wording "
    "that applied then may be missing from this text."
)


def short_title(statute: Statute) -> str:
    """Return the statute's title without its trailing SFS number.

    Args:
        statute: The parsed statute.

    Returns:
        For example 'Skollag' for 'Skollag (2010:800)'.
    """
    return statute.title.removesuffix(f" ({statute.sfs_number})").strip()


def predates_wording(wording: Provision, sfs_number: str, when: date) -> bool:
    """Return True if a date falls in a year before the act behind a wording was issued.

    The text gives most wordings no first day, but an act cannot apply before the
    year in its own SFS number. A wording without an amending act is the original
    one, from the statute itself.

    Args:
        wording: The wording.
        sfs_number: The statute's SFS number.
        when: The date asked about.

    Returns:
        True when the wording cannot have applied on ``when``.
    """
    issued = (wording.amended_by or sfs_number).split(":")[0]
    return when.year < int(issued)


def lookup_report(
    statute: Statute, address: Address, when: date, today: date, source_url: str
) -> str:
    """Describe the wording of one paragraph in force on a date.

    Args:
        statute: The parsed statute.
        address: The paragraph asked for.
        when: The date asked about.
        today: The date of the lookup, to decide whether ``when`` is in the past.
        source_url: The riksdagen document the text came from.

    Returns:
        The report. It quotes every wording in force on ``when`` verbatim. When
        none is, or when the wording comes from an act of a later year, it says
        so and lists the wordings the text holds.

    Raises:
        LookupError: If the statute has no paragraph at that address.
    """
    wordings = statute.find(address.chapter, address.paragraph)
    if not wordings:
        raise LookupError(f"{statute.title} has no {address.label}")

    title = short_title(statute)
    in_force = [wording for wording in wordings if wording.is_in_force_on(when)]
    lines = [f"Source: {source_url}, t.o.m. SFS {statute.amended_through}"]
    if when < today:
        lines.append(PAST_DATE_NOTE)
    lines.append("")

    known = [w for w in in_force if not predates_wording(w, statute.sfs_number, when)]
    if not known:
        if in_force:
            lines.append(
                f"This text does not hold any wording of {address.label} {statute.title} "
                f"that applied on {when.isoformat()}: what it holds was issued later."
            )
        else:
            lines.append(f"{address.label} {statute.title} is not in force on {when.isoformat()}.")
        lines.append("Wordings in this text:")
        lines.extend(f"  {wording.citation(title, statute.sfs_number)}" for wording in wordings)
        return "\n".join(lines)

    if len(known) > 1:
        lines.append(f"Warning: {len(known)} wordings are in force on {when.isoformat()}.")
    for wording in known:
        lines.extend(_quote(wording, title, statute.sfs_number, when, today))
    return "\n".join(lines).rstrip()


def _quote(wording: Provision, title: str, sfs_number: str, when: date, today: date) -> list[str]:
    """Format one wording in force: citation, date line and verbatim text.

    Args:
        wording: The wording to quote.
        title: The statute's short title.
        sfs_number: The statute's SFS number.
        when: The date asked about.
        today: The date of the lookup.

    Returns:
        The lines of the quotation, ending with a blank line.
    """
    began_unknown = when < today and wording.valid_from is None
    lines = [
        wording.citation(title, sfs_number),
        f"The text does not state when this wording began, which may be after {when.isoformat()}."
        if began_unknown
        else f"In force on {when.isoformat()}.",
    ]
    if wording.heading:
        lines.append(f"Heading: {wording.heading}")
    return [*lines, "", wording.text, ""]
