# The citable unit of a statute: one paragraph of one chapter in one wording.
# A provision carries the act that produced its wording and the interval in which
# that wording is in force, so two provisions can share a chapter and paragraph
# number and differ only in when they apply.

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from sfs_parser import patterns


class Provision(BaseModel):
    """One paragraph of a statute in one specific wording.

    A paragraph amended with a future effective date appears twice in the
    consolidated text: once with ``valid_until`` set to the changeover date and
    once with ``valid_from`` set to it. Both are Provisions with the same
    ``chapter`` and ``paragraph``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    chapter: str = Field(
        description="Chapter designation as printed, e.g. '5' or '6 a'; empty without chapters"
    )
    chapter_title: str = Field(description="Chapter heading text without the number")
    paragraph: str = Field(description="Paragraph designation as printed, e.g. '13' or '13 a'")
    heading: str | None = Field(
        default=None,
        description=(
            "The section heading the paragraph sits under, e.g. 'Kvarsittning': the nearest one "
            "above it in the chapter that is in force on the wording's first day, or today when "
            "the text states no first day. None when there is no such heading."
        ),
    )
    text: str = Field(description="Paragraph text with validity markers stripped")
    amended_by: str | None = Field(
        default=None,
        description="SFS number of the amending act, e.g. '2026:1198'",
    )
    amended_by_kind: str = Field(
        default="lag",
        description="Kind of the amending act, 'lag' or 'förordning', as printed with its number",
    )
    valid_from: date | None = Field(
        default=None,
        description="First day this wording is in force, from a 'Träder i kraft I' marker",
    )
    valid_until: date | None = Field(
        default=None,
        description=(
            "First day this wording is no longer in force, from an 'Upphör att gälla U' marker"
        ),
    )
    renumbered_to: str | None = Field(
        default=None,
        description=(
            "Address this paragraph is renumbered to, e.g. '12 kap. 7 c §'; without a chapter "
            "it is in the same chapter. The old address stops being valid on ``valid_until``, "
            "or already has when ``renumbered_by`` is set."
        ),
    )
    renumbered_by: str | None = Field(
        default=None,
        description=(
            "SFS number of the act that has moved this paragraph to ``renumbered_to``. The old "
            "address then holds only a note saying so, and is not in force on any date."
        ),
    )
    entry_undetermined: bool = Field(
        default=False,
        description=(
            "True when this wording enters into force 'den dag som regeringen bestämmer'. Such a "
            "wording is not in force on any date, because the date is not yet set."
        ),
    )
    expiry_undetermined: bool = Field(
        default=False,
        description=(
            "True when this wording stops applying 'den dag som regeringen bestämmer'. It is in "
            "force until then, and ``valid_until`` is empty because the date is not yet set."
        ),
    )
    repealed_by: str | None = Field(
        default=None,
        description=(
            "SFS number that repealed this paragraph. A repealed paragraph keeps its number "
            "and carries no validity marker, so it is excluded from what is in force explicitly."
        ),
    )

    @property
    def flat_text(self) -> str:
        """Return the text with soft line wraps removed.

        Riksdagen hard-wraps the source at about 65 columns, so a phrase longer
        than that is split by a newline and will not match a substring search.
        Single newlines are joined with a space; blank lines are kept, because
        they separate stycken. Use this for search and matching, and ``text``
        for quotation.

        Returns:
            The provision text with stycken preserved and soft wraps joined.
        """
        blocks = patterns.STYCKE_BREAK.split(self.text)
        joined = [" ".join(block.split()) for block in blocks]
        return "\n\n".join(block for block in joined if block)

    def is_in_force_on(self, when: date) -> bool:
        """Return True if this wording is in force on the given date.

        A provision with neither marker is treated as in force, which is how the
        consolidated text represents an unamended paragraph. A paragraph that has
        been repealed or renumbered is never in force at its address: the text
        names the act but not the date it took effect, so historical questions
        about when it stopped applying cannot be answered.

        Args:
            when: The date to test.

        Returns:
            True when ``when`` falls inside this provision's validity interval.
        """
        if self.repealed_by is not None or self.renumbered_by is not None:
            return False
        if self.entry_undetermined:
            return False
        if self.valid_from is not None and when < self.valid_from:
            return False
        return not (self.valid_until is not None and when >= self.valid_until)

    def citation(self, statute_title: str, sfs_number: str) -> str:
        """Build a citation string for this provision.

        The dates are stated in the statute's own terms. A wording is in force
        from ``valid_from`` and stops applying on ``valid_until``, so its last
        day in force is the day before ``valid_until``.

        Args:
            statute_title: Short title of the statute, e.g. 'skollagen'.
            sfs_number: The statute's own SFS number, e.g. '2010:800'.

        Returns:
            A citation naming chapter, paragraph, statute, amending act and
            validity, e.g. ``5 kap. 12 § skollagen (2010:800), lydelse enligt
            lag (2026:1198), upphör att gälla 2028-07-01``.
        """
        address = (
            f"{self.chapter} kap. {self.paragraph} §" if self.chapter else f"{self.paragraph} §"
        )
        parts = [f"{address} {statute_title} ({sfs_number})"]
        if self.amended_by:
            parts.append(f"lydelse enligt {self.amended_by_kind} ({self.amended_by})")
        if self.repealed_by:
            parts.append(f"upphävd genom lag ({self.repealed_by})")
        if self.renumbered_by:
            parts.append(f"har betecknats {self.renumbered_to} enligt lag ({self.renumbered_by})")
        if self.valid_from:
            parts.append(f"i kraft fr.o.m. {self.valid_from.isoformat()}")
        if self.entry_undetermined:
            parts.append("träder i kraft den dag som regeringen bestämmer")
        if self.valid_until and self.renumbered_to:
            parts.append(f"betecknas {self.renumbered_to} fr.o.m. {self.valid_until.isoformat()}")
        elif self.valid_until:
            parts.append(f"upphör att gälla {self.valid_until.isoformat()}")
        if self.expiry_undetermined:
            parts.append("upphör att gälla den dag som regeringen bestämmer")
        return ", ".join(parts)
