# Unit tests for the invariants: each must report a violation when one is built
# into the text, and stay silent on text that is consistent. A test that only
# ever sees clean input cannot tell a working invariant from a dead one.

from datetime import date

import pytest

from sfs_parser import Provision, Statute, parse_statute
from sfs_parser.invariants import (
    all_violations,
    back_matter_in_provisions,
    headings_in_text,
    markers_in_text,
    missing_chapters,
    missing_headings,
    missing_paragraphs,
    paragraph_gaps,
    paragraphs_in_text,
    repealed_in_force,
    unread_acts,
    version_clashes,
)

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


class TestRepealedInForce:
    """Provisions that say they are repealed but are read as law in force."""

    def test_reports_a_repeal_form_the_parser_does_not_know(self) -> None:
        """A repeal sentence that also gives a date is not read, and the invariant says so."""
        body = "5 kap. Test\n\n5 § Har upphävts den 1 juli 2020 genom lag (2020:1).\n"
        statute = parse_statute(_HEADER + body)
        assert statute.provisions[0].repealed_by is None
        assert repealed_in_force(statute, [date(2026, 8, 26)]) == ["2026-08-26: 5 kap. 5 §"]

    def test_a_condition_that_opens_with_the_same_words_is_not_reported(self) -> None:
        """'Har uppgifter lämnats ...' is a rule, not a repeal."""
        body = "5 kap. Test\n\n5 § Har uppgifter lämnats enligt lagen (2020:1), gäller detta.\n"
        assert repealed_in_force(parse_statute(_HEADER + body), [date(2026, 8, 26)]) == []

    def test_a_repeal_the_parser_reads_is_not_reported(self) -> None:
        """A repealed paragraph is not in force, so nothing is reported."""
        statute = parse_statute(_HEADER + "5 kap. Test\n\n5 § Har upphävts genom lag (2015:73).\n")
        assert repealed_in_force(statute, [date(2026, 8, 26)]) == []


class TestBackMatterInProvisions:
    """Transitional provisions or annexes read into a paragraph."""

    def test_reports_a_paragraph_holding_an_annex(self) -> None:
        """A provision whose text holds an annex heading is reported."""
        provision = Provision(
            chapter="29", chapter_title="Övrigt", paragraph="29", text="29 § Text.\n\nBilaga 1\n"
        )
        statute = Statute(sfs_number="2010:800", title="Testlag", provisions=[provision])
        assert back_matter_in_provisions(statute) == ["29 kap. 29 §"]

    def test_a_parsed_statute_with_back_matter_passes(self) -> None:
        """The parser stops before the back matter, so nothing is reported."""
        body = "1 kap. Test\n\n1 § Text.\n\n\nÖvergångsbestämmelser\n\n1. Text.\n"
        assert back_matter_in_provisions(parse_statute(_HEADER + body)) == []

    def test_all_violations_names_every_invariant(self) -> None:
        """The combined run reports each invariant under its own name."""
        statute = parse_statute(_HEADER + "1 kap. Test\n\n1 § Text.\n")
        assert all_violations(statute, [date(2026, 8, 26)]) == {
            "Missing chapters": [],
            "Gaps": [],
            "Clashes": [],
            "Repealed in force": [],
            "Back matter": [],
            "Headings in text": [],
            "Missing headings": [],
            "Paragraphs in text": [],
            "Markers in text": [],
            "Unread acts": [],
        }


class TestHeadingsInText:
    """Section headings or heading markers read into a paragraph's text."""

    def test_reports_a_paragraph_ending_with_the_next_heading(self) -> None:
        """11 § ends with the heading that 12 § sits under."""
        eleven = Provision(
            chapter="5",
            chapter_title="Trygghet",
            paragraph="11",
            text="11 § Text.\n\nTillfällig omplacering",
        )
        twelve = Provision(
            chapter="5",
            chapter_title="Trygghet",
            paragraph="12",
            heading="Tillfällig omplacering",
            text="12 § Text.",
        )
        statute = Statute(sfs_number="2010:800", title="Testlag", provisions=[eleven, twelve])
        assert headings_in_text(statute) == ["5 kap. 11 §"]

    def test_reports_a_heading_marker_in_the_text(self) -> None:
        """A '/Rubriken' line inside a paragraph is reported."""
        provision = Provision(
            chapter="3",
            chapter_title="Stöd",
            paragraph="3",
            text="3 § Text.\n\n/Rubriken träder i kraft I:2028-07-01/",
        )
        statute = Statute(sfs_number="2010:800", title="Testlag", provisions=[provision])
        assert headings_in_text(statute) == ["3 kap. 3 §"]

    def test_reports_a_heading_that_ends_in_an_abbreviation(self) -> None:
        """'Varor, tjänster och bostäder m.m.' ends with a full stop and is still a heading."""
        provision = Provision(
            chapter="2",
            chapter_title="Förbud",
            paragraph="11",
            text="11 § Förbudet gäller inte.\n\nVaror, tjänster och bostäder m.m.",
        )
        statute = Statute(sfs_number="2008:567", title="Testlag", provisions=[provision])
        assert headings_in_text(statute) == ["2 kap. 11 §"]

    def test_a_sentence_that_ends_in_an_abbreviation_is_not_reported(self) -> None:
        """Kommunallagen 11 kap. 23 § closes a sentence with 'skatt, m.m.' and is law."""
        body = "11 kap. Ekonomi\n\n23 § Bestämmelser finns i lagen (1965:269) om\nskatt, m.m.\n"
        assert headings_in_text(parse_statute(_HEADER + body)) == []


class TestMissingHeadings:
    """Paragraphs that lost the heading they sit under."""

    def test_reports_a_paragraph_without_the_heading_above_it(self) -> None:
        """6 § sits under the same heading as 5 § and must carry it."""
        provisions = [
            Provision(chapter="1", chapter_title="T", paragraph="4", text="4 § Fyra."),
            Provision(chapter="1", chapter_title="T", paragraph="5", heading="R", text="5 § Fem."),
            Provision(chapter="1", chapter_title="T", paragraph="6", text="6 § Sex."),
        ]
        statute = Statute(sfs_number="2010:800", title="Testlag", provisions=provisions)
        assert missing_headings(statute) == ["1 kap. 6 §"]

    def test_a_heading_yet_to_begin_covers_no_paragraph_in_force_today(self) -> None:
        """Brottsbalken 26 kap. gets its first heading on a date not yet set."""
        body = (
            "26 kap. Om fängelse\n\n"
            "/Rubriken träder i kraft I:den dag som regeringen bestämmer/\n"
            "Om den tillämpliga straffskalan\n\n"
            "1 § /Upphör att gälla U:den dag som regeringen bestämmer/\nGammal.\n\n"
            "1 § /Träder i kraft I:den dag som regeringen bestämmer/\nNy.\n\n2 § Text.\n"
        )
        statute = parse_statute(_HEADER + body)
        assert [p.heading for p in statute.provisions] == [
            None,
            "Om den tillämpliga straffskalan",
            None,
        ]
        assert missing_headings(statute) == []


class TestParagraphsInText:
    """The marker of one paragraph read into the text of another."""

    @pytest.mark.parametrize("marker", ["16 a §", "16\u00a0a §", "16 a\n§", "16a §", "17 §"])
    def test_reports_a_marker_that_opens_a_block(self, marker: str) -> None:
        """Every printing of a marker is reported, known to the parser or not."""
        provision = Provision(
            chapter="10",
            chapter_title="Grundskolan",
            paragraph="16",
            text=f"16 § Text. Lag (2025:729).\n\n{marker} Annan text.",
        )
        statute = Statute(sfs_number="2010:800", title="Testlag", provisions=[provision])
        assert len(paragraphs_in_text(statute)) == 1

    def test_a_reference_in_the_text_is_not_reported(self) -> None:
        """A reference inside a sentence, or to several paragraphs, is not a marker."""
        body = "10 kap. Test\n\n16 § Enligt\n17 § gäller detta.\n\n18 §§ och text.\n"
        assert paragraphs_in_text(parse_statute(_HEADER + body)) == []


class TestMissingChapters:
    """Chapter headings the parser did not see."""

    def test_reports_a_chapter_whose_heading_was_not_read(self) -> None:
        """Without its heading, the paragraphs of 2 kap. end up in 1 kap."""
        body = "1 kap. Test\n\n1 § Text.\n\nKap. 2 Test\n\n1 § Text.\n\n3 kap. Test\n\n1 § Text.\n"
        assert missing_chapters(parse_statute(_HEADER + body)) == ["2 kap."]

    def test_a_statute_without_chapters_misses_none(self) -> None:
        """Förvaltningslagen has no chapters."""
        assert missing_chapters(parse_statute(_HEADER + "1 § Text.\n")) == []


class TestMarkersInText:
    """Validity markers the parser did not read."""

    def test_reports_a_marker_that_dates_one_item_of_a_list(self) -> None:
        """The marker dates the item, which a provision has no field for."""
        body = (
            "2 kap. Test\n\n1 § Begrepp:\n\n/Upphör att gälla U:2027-01-01/\nsmåhusenhet i 15 §.\n"
        )
        statute = parse_statute(_HEADER + body)
        assert statute.provisions[0].valid_until is None
        assert markers_in_text(statute) == ["2 kap. 1 §"]

    def test_a_fraction_or_an_alternative_is_not_a_marker(self) -> None:
        """'/100/', 'och/eller' and school years occur in ordinary text."""
        body = (
            "2 kap. Test\n\n1 § Avgiften är 5 /100/ och/eller 6 /1 050/ kronor.\n"
            "Lagen träder i kraft läsåret 2018/19 och ska gälla till läsåret 2027/28.\n"
        )
        assert markers_in_text(parse_statute(_HEADER + body)) == []


class TestUnreadActs:
    """Amending acts printed last in a provision."""

    def test_reports_an_act_in_an_unknown_printing(self) -> None:
        """'Lag [2020:1]' is not a form the parser reads."""
        statute = parse_statute(_HEADER + "2 kap. Test\n\n1 § Text. Lag [2020:1].\n")
        assert unread_acts(statute) == ["2 kap. 1 § names 2020:1"]

    def test_an_act_the_parser_reads_is_not_reported(self) -> None:
        """The usual form gives the provision its amending act."""
        statute = parse_statute(_HEADER + "2 kap. Test\n\n1 § Text. Lag (2020:1).\n")
        assert unread_acts(statute) == []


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
