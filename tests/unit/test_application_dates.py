# Unit tests for the wordings that are in force before they are applied, on the
# pinned text of skollagen. A missing notice shows a wording as current that the
# schools do not follow yet, and a wrong one says that current law is not.

from datetime import date

import pytest

from benchmark.corpus import load_manifest, read_pinned
from scripts.application_dates import Notice, load_application_dates, missing_sources, notices
from sfs_parser import parse_statute
from sfs_parser.transitional import transitional_provisions

TODAY = date(2026, 12, 31)


@pytest.fixture(scope="module")
def skollagen() -> str:
    """The pinned text of skollagen."""
    return read_pinned(next(e for e in load_manifest() if e.sfs_number == "2010:800"))


@pytest.fixture(scope="module")
def found(skollagen: str) -> dict[tuple[str, str, str | None], Notice]:
    """Every notice for skollagen, by chapter, paragraph and act."""
    marked = notices(load_application_dates(), parse_statute(skollagen), TODAY)
    return {(n.chapter, n.paragraph, n.amended_by): n for n in marked}


def test_every_entry_quotes_the_transitional_provisions(skollagen: str) -> None:
    """The quotes are in the text, and a changed text is reported."""
    entries = load_application_dates()
    provisions = transitional_provisions(skollagen)
    assert missing_sources(entries, provisions) == []
    provisions["2025:730"] = "1. Denna lag träder i kraft den 1 juli 2026."
    assert len(missing_sources(entries, provisions)) == 1


def test_every_wording_of_the_listed_acts_has_a_notice(
    skollagen: str, found: dict[tuple[str, str, str | None], Notice]
) -> None:
    """The lists in the YAML file leave out no wording that these acts wrote."""
    whole = {"2025:729", "2025:730", "2026:737", "2026:1244"}
    amending = {act for e in load_application_dates() for act in e.amended_by}
    for provision in parse_statute(skollagen).provisions:
        if provision.amended_by in whole | amending:
            assert (provision.chapter, provision.paragraph, provision.amended_by) in found


def test_a_wording_that_is_not_applied_yet(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """3 kap. 4 § has been in force since July 2026 and is applied from July 2028."""
    notice = found["3", "4", "2025:729"]
    assert notice.applies_from == date(2028, 7, 1)
    assert not notice.part
    assert notice.older_missing
    assert notice.older_url == "https://lagen.nu/2010:800/konsolidering/2025:625#K3P4"
    assert ("3", "4", "2026:1242") not in found


def test_an_exception_within_an_act_has_its_own_date(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """3 kap. 12 j § is applied half a year before the rest of the act."""
    assert found["3", "12 j", "2026:736"].applies_from == date(2028, 1, 1)


def test_a_later_act_on_the_same_paragraph_gives_a_partial_notice(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """2 kap. 31 § mixes a change that applies now with one that does not."""
    notice = found["2", "31", "2026:760"]
    assert notice.part
    assert notice.act == "2025:729"
    assert notice.older_url is None


def test_wordings_that_apply_at_once_have_no_notice(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """Unlisted paragraphs and the exempt wordings are left alone."""
    assert not [key for key in found if key[:2] in {("3", "5"), ("5", "4 d"), ("5", "12")}]


def test_repealed_paragraphs_and_chapters_that_still_apply(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """Förskoleklassen follows the repealed 9 kap. until July 2028."""
    assert found["9", "", None].applies_from == date(2028, 7, 1)
    assert found["7", "11 a", None].act == "2025:729"


def test_the_act_that_wrote_a_wording_decides(
    found: dict[tuple[str, str, str | None], Notice],
) -> None:
    """22 kap. 13 § was written by two of the acts, and each wording follows its own."""
    assert found["22", "13", "2026:1243"].act == "2026:1243"
    assert found["22", "13", "2026:1244"].act == "2026:1244"
    assert not found["22", "13", "2026:1244"].part
