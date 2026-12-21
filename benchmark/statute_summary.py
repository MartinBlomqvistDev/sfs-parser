# One row of the benchmark's table over all statutes: what was parsed and every
# invariant violation found. The violations need no ground truth, so they are
# the columns that can reveal a parser error on any statute.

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
    violations: dict[str, list[str]] = Field(
        description="Invariant name to a description of each violation, in report order"
    )
