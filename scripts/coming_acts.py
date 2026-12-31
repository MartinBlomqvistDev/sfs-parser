# The acts behind the coming changes, for the page that lists them. coming_acts.yaml
# says what each act is about and when its changes are applied; this module checks
# the entries against the statute's own transitional provisions.

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

ENTRIES = Path(__file__).parent / "coming_acts.yaml"


class ComingAct(BaseModel):
    """An act whose changes have yet to enter into force."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    statute: str
    act: str
    topic: str = Field(description="What the act is about, as a heading")
    used: str = Field(default="", description="When or for whom the changes are applied")
    sources: list[str] = Field(default=[], description="Quotes that `used` rests on")


def load_coming_acts(path: Path = ENTRIES) -> list[ComingAct]:
    """Load the entries.

    Args:
        path: The YAML file.

    Returns:
        The entries in file order.
    """
    return [ComingAct.model_validate(e) for e in yaml.safe_load(path.read_text("utf-8"))]


def missing_quotes(acts: list[ComingAct], provisions: dict[str, str]) -> list[str]:
    """Find quotes that are no longer in the transitional provisions.

    Args:
        acts: The entries of one statute.
        provisions: The statute's transitional provisions by act.

    Returns:
        One description per quote whose entry must be read again.
    """
    return [
        f"the transitional provisions of {entry.act} no longer say '{quote}'"
        for entry in acts
        for quote in entry.sources
        if quote not in " ".join(provisions.get(entry.act, "").split())
    ]
