# The groups behind the page on support for pupils. support_rules.yaml says in plain
# Swedish what changes. Each group carries a fingerprint of the wordings it was written
# from, so an amendment to any of them is noticed before the page says something untrue.

import hashlib
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from sfs_parser import Statute

STATUTE = "2010:800"
CHANGE_DATE = date(2028, 7, 1)
ENTRIES = Path(__file__).parent / "support_rules.yaml"


class SupportRule(BaseModel):
    """One part of the support rules and what changes in it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    heading: str
    old: str = Field(description="The rule before the change, in plain Swedish")
    new: str = Field(description="The rule after the change, in plain Swedish")
    notes: list[str] = Field(default=[], description="What else the reader must know")
    paragraphs: list[str] = Field(min_length=1, description="Addresses such as '3:5 a'")
    also: list[str] = Field(default=[], description="Paragraphs read but not shown")
    read: str = Field(description="Fingerprint of the wordings the texts were written from")


def load_support_rules(path: Path = ENTRIES) -> list[SupportRule]:
    """Load the groups.

    Args:
        path: The YAML file.

    Returns:
        The groups in file order.
    """
    return [SupportRule.model_validate(e) for e in yaml.safe_load(path.read_text("utf-8"))]


def current_rules(today: date, path: Path = ENTRIES) -> list[SupportRule]:
    """Load the groups while the change is still to come.

    The source drops the old wordings once the new ones are in force, so after the
    change there is nothing left to compare.

    Args:
        today: The date of the run.
        path: The YAML file.

    Returns:
        The groups, or none from the day of the change.
    """
    return load_support_rules(path) if today < CHANGE_DATE else []


def support_page(rules: list[SupportRule]) -> dict[str, object]:
    """Describe the groups for the page.

    Args:
        rules: The groups.

    Returns:
        The content of support.json.
    """
    return {
        "statute": STATUTE,
        "date": CHANGE_DATE.isoformat(),
        "rules": [r.model_dump(exclude={"also", "read"}) for r in rules],
    }


def fingerprint(rule: SupportRule, statute: Statute) -> str:
    """Hash every wording of the paragraphs a group was written from.

    Line breaks are left out, so a text that is only set differently keeps its
    fingerprint.

    Args:
        rule: The group.
        statute: The parsed statute.

    Returns:
        The first twelve characters of the SHA-256 digest.
    """
    addresses = {*rule.paragraphs, *rule.also}
    wordings = [
        f"{p.chapter}:{p.paragraph} {p.valid_from} {p.valid_until} {' '.join(p.text.split())}"
        for p in statute.provisions
        if f"{p.chapter}:{p.paragraph}" in addresses
    ]
    return hashlib.sha256("\n".join(wordings).encode("utf-8")).hexdigest()[:12]


def outdated(rules: list[SupportRule], statute: Statute) -> list[str]:
    """Find groups whose paragraphs are no longer as they were read.

    Args:
        rules: The groups.
        statute: The parsed statute.

    Returns:
        One description per group that must be read again, and per paragraph that does
        not change on the day of the change.
    """
    changing = {
        f"{p.chapter}:{p.paragraph}"
        for p in statute.provisions
        if CHANGE_DATE in (p.valid_from, p.valid_until)
    }
    return [
        f"'{rule.heading}' was written from other wordings, the fingerprint is now {now}"
        for rule in rules
        if (now := fingerprint(rule, statute)) != rule.read
    ] + [
        f"{address} does not change on {CHANGE_DATE}"
        for rule in rules
        for address in rule.paragraphs
        if address not in changing
    ]
