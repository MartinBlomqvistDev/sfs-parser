# A chapter heading found while scanning the document, with any validity marker
# that dates the whole chapter. The parser uses it to cut the document into
# chapter bodies; callers see the resulting Chapter instead.

from datetime import date
from typing import NamedTuple


class ChapterStart(NamedTuple):
    """A located chapter heading and any validity that applies to the whole chapter.

    Attributes:
        line: Zero-based line index of the heading.
        designation: Chapter designation as printed, e.g. '5' or '6 a'.
        title: Heading text without the number.
        valid_from: Date the whole chapter enters into force, if a chapter marker says so.
        valid_until: Date the whole chapter stops applying, if a chapter marker says so.
        entry_undetermined: True when the chapter enters into force on a date not yet set.
        expiry_undetermined: True when the chapter stops applying on a date not yet set.
    """

    line: int
    designation: str
    title: str
    valid_from: date | None
    valid_until: date | None
    entry_undetermined: bool = False
    expiry_undetermined: bool = False
