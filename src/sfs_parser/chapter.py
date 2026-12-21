# A chapter heading as located in the document. Chapters are kept apart from the
# provisions because a repealed chapter keeps its heading and has no paragraphs,
# so a chapter list derived from the provisions would silently drop it.

from pydantic import BaseModel, ConfigDict, Field


class Chapter(BaseModel):
    """A chapter heading located in the document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    designation: str = Field(description="Chapter designation as printed, e.g. '5' or '6 a'")
    title: str = Field(description="Heading text without the number")
    line: int = Field(ge=0, description="Zero-based line index of the heading")
