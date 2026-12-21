# One row of the benchmark's table over all statutes: what was parsed and how
# many invariant violations were found. Gaps and clashes are the two columns
# that can reveal a parser error without any ground truth.

from pydantic import BaseModel, ConfigDict, Field


class StatuteSummary(BaseModel):
    """Parse counts and invariant results for one statute."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    short_title: str = Field(description="Name used in citations, e.g. 'skollagen'")
    sfs_number: str = Field(description="The statute's SFS number")
    amended_through: str | None = Field(description="Consolidation read")
    chapters: int = Field(ge=0, description="Chapter headings found")
    provisions: int = Field(ge=0, description="Provisions parsed, one per wording")
    multi_wording: int = Field(ge=0, description="Addresses with more than one wording")
    repealed: int = Field(ge=0, description="Provisions read as repealed")
    gaps: list[str] = Field(description="Chapters with a missing paragraph number")
    clashes: list[str] = Field(description="Addresses with two wordings in force on one date")
    repealed_in_force: list[str] = Field(
        description="Provisions in force whose own text says they have been repealed"
    )
