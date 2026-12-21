# Unit tests for the export: a query on the exported rows alone must give the same
# wordings in force as the parsed statute, for every provision of the six pinned
# statutes. A field the query needs but the export drops shows up here.

from datetime import date

import pytest

from benchmark.corpus import load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry
from sfs_parser.export import Row, export_rows
from sfs_parser.parser import parse_statute


def in_force(row: Row, when: str) -> bool:
    """Decide from one exported row whether its wording is in force.

    Args:
        row: The exported row.
        when: The date to test, as an ISO string; ISO dates sort as text.

    Returns:
        True when the wording applies on the date.
    """
    if row["repealed_by"] or row["renumbered_by"] or row["valid_from_undetermined"]:
        return False
    starts, ends = row["valid_from"], row["valid_to"]
    return (not starts or str(starts) <= when) and (not ends or when < str(ends))


@pytest.mark.parametrize("entry", load_manifest(), ids=lambda entry: entry.short_title)
def test_exported_rows_give_the_same_wordings_in_force(entry: CorpusEntry) -> None:
    """The rows and the parser agree on every provision and date tested."""
    statute = parse_statute(read_pinned(entry))
    rows = export_rows(statute)
    for when in (date(2026, 8, 26), date(2028, 7, 1), date(2029, 1, 1)):
        expected = [provision.is_in_force_on(when) for provision in statute.provisions]
        assert [in_force(row, when.isoformat()) for row in rows] == expected


def test_wordings_that_wait_for_a_date_are_marked() -> None:
    """Socialtjänstlagen 30 kap. 6 a § changes on a day the government has yet to set."""
    entry = next(entry for entry in load_manifest() if entry.sfs_number == "2025:400")
    rows = export_rows(parse_statute(read_pinned(entry)))
    flags = [
        (row["valid_from_undetermined"], row["valid_to_undetermined"])
        for row in rows
        if (row["chapter"], row["paragraph"]) == ("30", "6 a")
    ]
    assert flags == [(False, True), (True, False)]
