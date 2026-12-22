# A section heading found above a paragraph, with the dates its markers state. The
# parser uses it to choose the heading each wording sits under; callers see only
# the heading's text, on the Provision.

from datetime import date
from typing import NamedTuple


class SectionHeading(NamedTuple):
    """A section heading and the dates between which it is in force.

    Attributes:
        text: The heading, with its lines joined.
        valid_from: First day the heading is in force, if a marker says so.
        valid_until: First day it is no longer in force, if a marker says so.
        entry_undetermined: True when it enters into force on a date not yet set.
        expiry_undetermined: True when it stops applying on a date not yet set.
    """

    text: str
    valid_from: date | None = None
    valid_until: date | None = None
    entry_undetermined: bool = False
    expiry_undetermined: bool = False

    def covers(self, first_day: date | None, entry_undetermined: bool) -> bool:
        """Return True if the heading is in force when a wording begins to apply.

        Args:
            first_day: First day of the wording, or None when the text states none.
                Such a wording has already begun, so a heading still to come does
                not cover it.
            entry_undetermined: True when the wording waits for a date not yet set.

        Returns:
            True when a paragraph below the heading sits under it on that day.
        """
        if entry_undetermined:
            return self.valid_until is None and not self.expiry_undetermined
        if self.entry_undetermined:
            return False
        if first_day is None:
            return self.valid_from is None
        has_begun = self.valid_from is None or self.valid_from <= first_day
        has_ended = self.valid_until is not None and self.valid_until <= first_day
        return has_begun and not has_ended
