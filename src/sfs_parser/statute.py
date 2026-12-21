# A parsed consolidated statute: its header fields, its chapters and its
# provisions in document order. The two lookups a caller needs, every wording of
# one paragraph and everything in force on one date, live here.

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from sfs_parser.chapter import Chapter
from sfs_parser.provision import Provision


class Statute(BaseModel):
    """A parsed consolidated statute."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sfs_number: str = Field(description="The statute's SFS number, e.g. '2010:800'")
    title: str = Field(description="Full title line, e.g. 'Skollag (2010:800)'")
    amended_through: str | None = Field(
        default=None,
        description="SFS number from the 'Ändrad: t.o.m. SFS' header line",
    )
    chapters: list[Chapter] = Field(default_factory=list)
    provisions: list[Provision] = Field(default_factory=list)

    @property
    def chapter_designations(self) -> list[str]:
        """Return every chapter designation found, in document order.

        Returns:
            Chapter designations such as '5' or '6 a'.
        """
        return [chapter.designation for chapter in self.chapters]

    def in_force_on(self, when: date) -> list[Provision]:
        """Return the provisions in force on the given date.

        Args:
            when: The date to filter by.

        Returns:
            Provisions whose validity interval contains ``when``.
        """
        return [provision for provision in self.provisions if provision.is_in_force_on(when)]

    def find(self, chapter: str, paragraph: str) -> list[Provision]:
        """Return every wording of one paragraph, in document order.

        Args:
            chapter: Chapter designation as printed, e.g. '6 a'.
            paragraph: Paragraph designation as printed, e.g. '13 a'.

        Returns:
            All matching provisions, which may be more than one.
        """
        return [
            provision
            for provision in self.provisions
            if provision.chapter == chapter and provision.paragraph == paragraph
        ]
