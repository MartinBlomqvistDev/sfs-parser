# One statute in the pinned benchmark corpus, as listed in corpus/manifest.yaml.
# The checksum is taken over the text with LF line endings, so a file that has
# been altered or re-encoded fails loudly instead of changing the result.

from pydantic import BaseModel, ConfigDict, Field


class CorpusEntry(BaseModel):
    """A pinned statute text and the facts needed to verify and cite it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sfs_number: str = Field(description="The statute's SFS number, e.g. '2010:800'")
    short_title: str = Field(description="Name used in citations, e.g. 'skollagen'")
    amended_through: str = Field(description="Last amending act in this consolidation")
    source_url: str = Field(description="Where riksdagen serves the latest consolidation")
    retrieved: str = Field(description="When this copy was downloaded, as precisely as known")
    file: str = Field(description="Gzipped text file name inside the corpus directory")
    sha256: str = Field(description="SHA-256 of the uncompressed text with LF line endings")
