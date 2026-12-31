# Which wordings are in force before they are applied. application_dates.yaml lists
# the acts; this module checks each entry against the statute's own transitional
# provisions and finds the wordings it concerns, for the site to mark.

from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from sfs_parser import Statute

ENTRIES = Path(__file__).parent / "application_dates.yaml"


class ExemptWording(BaseModel):
    """A wording of a listed paragraph that is applied as soon as it is in force."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chapter: str
    paragraph: str
    act: str


class ApplicationDate(BaseModel):
    """An act that is applied later than it enters into force."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    statute: str
    act: str
    amended_by: list[str] = []
    in_force: date
    applies_from: date
    source: str = Field(description="Quote from the act's transitional provisions")
    applies: str
    older: str = ""
    paragraphs: dict[str, list[str]] = {}
    repealed: dict[str, list[str]] = {}
    exempt: list[ExemptWording] = []
    older_url: str | None = None
    changed_since: dict[str, list[str]] = {}


class Notice(BaseModel):
    """What the site says about one wording, or about a repealed paragraph or chapter."""

    model_config = ConfigDict(frozen=True)

    chapter: str
    paragraph: str = Field(description="Empty for a whole chapter")
    amended_by: str | None = Field(description="Act of the wording; None when repealed")
    part: bool = Field(description="Whether another act has since amended the same wording")
    act: str
    in_force: date
    applies_from: date
    applies: str
    older: str
    older_missing: bool = Field(description="Whether the older wording has left the text")
    older_url: str | None


def load_application_dates(path: Path = ENTRIES) -> list[ApplicationDate]:
    """Load the entries.

    Args:
        path: The YAML file.

    Returns:
        The entries in file order.
    """
    return [ApplicationDate.model_validate(e) for e in yaml.safe_load(path.read_text("utf-8"))]


def missing_sources(entries: list[ApplicationDate], provisions: dict[str, str]) -> list[str]:
    """Find entries whose quote is no longer in the transitional provisions.

    Args:
        entries: The entries of one statute.
        provisions: The statute's transitional provisions by act.

    Returns:
        One description per entry that must be read again.
    """
    return [
        f"the transitional provisions of {entry.act} no longer say '{entry.source}'"
        for entry in entries
        if entry.source not in " ".join(provisions.get(entry.act, "").split())
    ]


def _older_url(entry: ApplicationDate, chapter: str, paragraph: str) -> str | None:
    if entry.older_url is None or paragraph in entry.changed_since.get(chapter, []):
        return None
    anchor = f"K{chapter}P{paragraph}" if paragraph else f"K{chapter}"
    return f"{entry.older_url}#{anchor.replace(' ', '')}"


def _changed(entry: ApplicationDate, statute: Statute) -> list[tuple[str, str, str]]:
    """List the wordings an entry concerns, as chapter, paragraph and act."""
    exempt = {(e.chapter, e.paragraph, e.act) for e in entry.exempt}
    return [
        (provision.chapter, provision.paragraph, provision.amended_by)
        for provision in statute.provisions
        if provision.paragraph in entry.paragraphs.get(provision.chapter, [])
        and provision.amended_by is not None
        and (provision.chapter, provision.paragraph, provision.amended_by) not in exempt
        and (provision.valid_until is None or provision.valid_until > entry.in_force)
        and (provision.valid_from is None or provision.valid_from < entry.applies_from)
    ]


def notices(entries: list[ApplicationDate], statute: Statute, today: date) -> list[Notice]:
    """Find every wording that is in force before it is applied.

    A listed paragraph that a later act has amended again still carries the listed
    act's change, so it is marked too, as applied in part.

    Args:
        entries: The entries of this statute.
        statute: The parsed statute.
        today: The date of the text, which decides whether the older wording has left it.

    Returns:
        At most one notice per wording. When two acts concern the same wording, the
        one that wrote it comes first.
    """
    found: dict[tuple[str, str, str | None], Notice] = {}
    for entry in entries:
        concerned: list[tuple[str, str, str | None]] = [*_changed(entry, statute)]
        for chapter, paragraphs in entry.repealed.items():
            concerned += [(chapter, paragraph, None) for paragraph in paragraphs or [""]]
        for chapter, paragraph, act in concerned:
            part = act is not None and act not in (entry.act, *entry.amended_by)
            known = found.get((chapter, paragraph, act))
            if known is not None and (part or not known.part):
                continue
            found[chapter, paragraph, act] = Notice(
                chapter=chapter,
                paragraph=paragraph,
                amended_by=act,
                part=part,
                act=entry.act,
                in_force=entry.in_force,
                applies_from=entry.applies_from,
                applies=entry.applies,
                older=entry.older,
                older_missing=entry.in_force <= today,
                older_url=_older_url(entry, chapter, paragraph),
            )
    return list(found.values())
