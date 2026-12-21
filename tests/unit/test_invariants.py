# Unit tests for the invariants: each must report a violation when one is built
# into the text, and stay silent on text that is consistent. A test that only
# ever sees clean input cannot tell a working invariant from a dead one.

from datetime import date

from sfs_parser import parse_statute
from sfs_parser.invariants import missing_paragraphs, paragraph_gaps, version_clashes

_HEADER = "Testlag (2010:800)\n\nSFS nr:     2010:800\nÄndrad:     t.o.m. SFS 2026:1621\n\n"


class TestParagraphGaps:
    """Missing paragraph numbers inside a chapter."""

    def test_reports_a_missing_paragraph(self) -> None:
        """2 § is missing between 1 § and 3 §."""
        statute = parse_statute(_HEADER + "1 kap. Test\n\n1 § Ett.\n\n3 § Tre.\n")
        assert paragraph_gaps(statute) == ["1 kap.: missing §§ [2]"]

    def test_lettered_paragraphs_do_not_count_as_gaps(self) -> None:
        """'1 a §' between 1 § and 2 § is not a gap."""
        statute = parse_statute(_HEADER + "1 kap. Test\n\n1 § Ett.\n\n1 a § A.\n\n2 § Två.\n")
        assert missing_paragraphs(statute) == {"1": []}
        assert paragraph_gaps(statute) == []

    def test_accepts_a_statute_without_chapters(self) -> None:
        """The implicit chapter of a chapterless statute is checked too."""
        statute = parse_statute(_HEADER + "1 § Ett.\n\n3 § Tre.\n")
        assert paragraph_gaps(statute) == ["missing §§ [2]"]


class TestVersionClashes:
    """Two wordings of one address in force on the same date."""

    def test_reports_two_undated_wordings(self) -> None:
        """Two undated wordings of 12 § are both in force on every date."""
        body = "5 kap. Test\n\n12 § Ett. Lag (2026:1).\n\n12 § Två. Lag (2026:2).\n"
        statute = parse_statute(_HEADER + body)
        assert version_clashes(statute, [date(2026, 8, 26)]) == ["2026-08-26: 5 kap. 12 §"]

    def test_dated_wordings_do_not_clash(self) -> None:
        """Wordings that hand over on one date never overlap."""
        body = (
            "5 kap. Test\n\n"
            "12 § /Upphör att gälla U:2028-07-01/\nGammal.\n\n"
            "12 § /Träder i kraft I:2028-07-01/\nNy.\n"
        )
        statute = parse_statute(_HEADER + body)
        dates = [date(2026, 8, 26), date(2028, 7, 1), date(2029, 1, 1)]
        assert version_clashes(statute, dates) == []
