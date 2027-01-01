# Unit tests for the page on support for pupils, on the pinned text of skollagen. Each
# summary was written from certain wordings, and a change in any of them must be found.

from datetime import date, timedelta

import pytest

from benchmark.corpus import load_manifest, read_pinned
from scripts.support_rules import (
    CHANGE_DATE,
    STATUTE,
    current_rules,
    load_support_rules,
    outdated,
    support_page,
)
from sfs_parser import Statute, parse_statute


@pytest.fixture(scope="module")
def skollagen() -> Statute:
    """The pinned text of skollagen, parsed."""
    return parse_statute(read_pinned(next(e for e in load_manifest() if e.sfs_number == STATUTE)))


def test_every_group_was_written_from_the_wordings_in_the_text(skollagen: Statute) -> None:
    """The fingerprints match, and every paragraph shown changes on the day."""
    assert outdated(load_support_rules(), skollagen) == []


def test_an_amended_paragraph_is_reported(skollagen: Statute) -> None:
    """One changed word in one wording is enough, and a new line break is not."""
    rule = load_support_rules()[0]
    amended, reset = (
        skollagen.model_copy(
            update={
                "provisions": [
                    p.model_copy(update={"text": p.text.replace(before, after)})
                    if (p.chapter, p.paragraph) == ("3", "5 c")
                    else p
                    for p in skollagen.provisions
                ]
            }
        )
        for before, after in (("en månad", "tre månader"), (" ", "\n"))
    )
    assert len(outdated([rule], amended)) == 1
    assert outdated([rule], reset) == []


def test_a_paragraph_that_keeps_its_text_is_reported(skollagen: Statute) -> None:
    """The page cannot compare a paragraph that does not change."""
    rule = load_support_rules()[0].model_copy(update={"paragraphs": ["3:6"]})
    assert "3:6 does not change on 2028-07-01" in outdated([rule], skollagen)


def test_no_paragraph_is_in_two_groups() -> None:
    """A reader meets each paragraph once."""
    paragraphs = [address for rule in load_support_rules() for address in rule.paragraphs]
    assert len(paragraphs) == len(set(paragraphs))


def test_the_comparison_ends_on_the_day_of_the_change() -> None:
    """The source no longer has the old wordings from that day."""
    assert current_rules(CHANGE_DATE - timedelta(days=1))
    assert current_rules(CHANGE_DATE) == []


def test_the_page_gets_the_summaries_without_the_fingerprints() -> None:
    """support.json holds what the page shows."""
    page = support_page(load_support_rules()[:1])
    assert (page["statute"], page["date"]) == ("2010:800", date(2028, 7, 1).isoformat())
    assert isinstance(page["rules"], list)
    assert set(page["rules"][0]) == {"heading", "old", "new", "notes", "paragraphs"}
