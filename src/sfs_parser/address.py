# The address of a paragraph as a user writes it, such as '5 kap. 12 §'. It is
# parsed once at the command line so that a malformed address fails there, with a
# message, instead of silently matching nothing.

from pydantic import BaseModel, ConfigDict, Field

from sfs_parser import patterns


class Address(BaseModel):
    """A chapter and paragraph designation, as printed in the statute."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chapter: str = Field(
        description="Chapter designation, e.g. '5' or '26 a'; empty without chapters"
    )
    paragraph: str = Field(description="Paragraph designation, e.g. '12' or '11 a'")

    @classmethod
    def parse(cls, text: str) -> "Address":
        """Parse an address such as '5 kap. 12 §' or '49 §'.

        Args:
            text: The address as written.

        Returns:
            The parsed address.

        Raises:
            ValueError: If the text is not an address.
        """
        match = patterns.ADDRESS.match(text)
        if match is None:
            raise ValueError(f"Not an address: {text!r}. Write it as '5 kap. 12 §' or '12 §'.")
        return cls(chapter=match.group(1) or "", paragraph=match.group(2))

    @property
    def label(self) -> str:
        """Return the address in the statute's own form.

        Returns:
            For example '5 kap. 12 §', or '12 §' without a chapter.
        """
        if self.chapter:
            return f"{self.chapter} kap. {self.paragraph} §"
        return f"{self.paragraph} §"
