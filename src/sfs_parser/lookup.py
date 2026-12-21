# Answer "what did this paragraph say on this date" from a parsed statute, as text
# for the command line. The answer quotes the wording verbatim and says plainly
# when no wording is in force, and it warns when the date is in the past, because
# riksdagen removes a wording from the consolidation once it stops applying.

from datetime import date

from sfs_parser.address import Address
from sfs_parser.provision import Provision
from sfs_parser.statute import Statute

PAST_DATE_NOTE = (
    "Note: riksdagen removes a wording from the consolidated text once it stops "
    "applying. For a date in the past, the wording that applied then may be missing "
    "from this text."
)


def short_title(statute: Statute) -> str:
    """Return the statute's title without its trailing SFS number.

    Args:
        statute: The parsed statute.

    Returns:
        For example 'Skollag' for 'Skollag (2010:800)'.
    """
    return statute.title.removesuffix(f" ({statute.sfs_number})").strip()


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
        The report. It quotes every wording in force on ``when`` verbatim, or
        says that none is and lists the wordings the text holds.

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

    if not in_force:
        lines.append(f"{address.label} {statute.title} is not in force on {when.isoformat()}.")
        lines.append("Wordings in this text:")
        lines.extend(f"  {wording.citation(title, statute.sfs_number)}" for wording in wordings)
        return "\n".join(lines)

    if len(in_force) > 1:
        lines.append(f"Warning: {len(in_force)} wordings are in force on {when.isoformat()}.")
    for wording in in_force:
        lines.extend(_quote(wording, title, statute.sfs_number, when))
    return "\n".join(lines).rstrip()


def _quote(wording: Provision, title: str, sfs_number: str, when: date) -> list[str]:
    """Format one wording in force: citation, date line and verbatim text.

    Args:
        wording: The wording to quote.
        title: The statute's short title.
        sfs_number: The statute's SFS number.
        when: The date asked about.

    Returns:
        The lines of the quotation, ending with a blank line.
    """
    lines = [wording.citation(title, sfs_number), f"In force on {when.isoformat()}."]
    if wording.heading:
        lines.append(f"Heading: {wording.heading}")
    return [*lines, "", wording.text, ""]
