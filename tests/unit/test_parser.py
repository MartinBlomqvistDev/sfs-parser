# Unit tests for the structural parser and the provision model. Each test
# reproduces a layout that occurs in real statutes: skollagen, kommunallagen,
# socialtjänstlagen or förvaltningslagen. The fixtures are synthetic so the suite
# needs no network and no cached corpus.

from datetime import date

import pytest

from sfs_parser import Provision, parse_statute
from sfs_parser.invariants import version_clashes
from sfs_parser.parser import chapter_sort_key, find_chapter_starts

_HEADER = """Testlag (2010:800)

SFS nr:     2010:800
Departement/myndighet:   Utbildningsdepartementet
Utfärdad:   2010-06-23
Ändrad:     t.o.m. SFS 2026:1621

"""


def build(body: str) -> str:
    """Prefix a document body with a valid SFS header block.

    Args:
        body: The chapter and paragraph text to parse.

    Returns:
        A complete document the parser will accept.
    """
    return _HEADER + body


class TestHeader:
    """The header block: SFS number, amendment level and title."""

    def test_reads_sfs_number_and_amendment_level(self) -> None:
        """The header fields are read from their own lines."""
        statute = parse_statute(build("1 kap. Inledning\n\n1 § Text här.\n"))
        assert statute.sfs_number == "2010:800"
        assert statute.amended_through == "2026:1621"
        assert statute.title == "Testlag (2010:800)"

    def test_crlf_and_lf_text_parse_the_same(self) -> None:
        """Text as riksdagen serves it, with CRLF, parses like the LF form."""
        body = "5 kap. Trygghet\n\nTillfällig omplacering\n\n12 § Text.\nMer text.\n"
        lf = parse_statute(build(body))
        crlf = parse_statute(build(body).replace("\n", "\r\n"))
        assert crlf == lf

    def test_rejects_a_document_that_is_not_sfs(self) -> None:
        """Text without an 'SFS nr:' line fails loudly."""
        with pytest.raises(ValueError, match="SFS nr"):
            parse_statute("Just some text\n\n1 § Not a statute.\n")


class TestChapterDetection:
    """Chapter headings, as against cross-references that wrap onto a new line."""

    def test_finds_a_plain_chapter(self) -> None:
        """A heading opening a block is a chapter."""
        statute = parse_statute(build("5 kap. Trygghet och studiero\n\n1 § Text.\n"))
        assert statute.chapter_designations == ["5"]
        assert statute.chapters[0].title == "Trygghet och studiero"

    def test_rejects_a_wrapped_cross_reference(self) -> None:
        """'7 kap. 23 §, eller' at the start of a line is part of a list."""
        body = "1 kap. Inledning\n\n1 § Se vidare\n\n7 kap. 23 §, eller\n\n2 § Mer text.\n"
        statute = parse_statute(build(body))
        assert statute.chapter_designations == ["1"]

    def test_finds_a_lettered_chapter(self) -> None:
        """'6 a kap.' is its own chapter, not part of 6 kap."""
        body = "6 kap. Först\n\n1 § Ett.\n\n6 a kap. Sedan\n\n1 § Två.\n"
        statute = parse_statute(build(body))
        assert statute.chapter_designations == ["6", "6 a"]
        assert [p.chapter for p in statute.provisions] == ["6", "6 a"]

    def test_joins_a_wrapped_heading_that_breaks_after_och(self) -> None:
        """A heading wrapping after 'och' is joined before the cross-reference test."""
        body = (
            "3 kap. Kommunernas och regionernas organisation och\nverksamhetsformer\n\n1 § Text.\n"
        )
        statute = parse_statute(build(body))
        assert statute.chapters[0].title == (
            "Kommunernas och regionernas organisation och verksamhetsformer"
        )

    def test_keeps_a_repealed_chapter_with_no_paragraphs(self) -> None:
        """A repealed chapter keeps its heading and has no provisions."""
        body = "8 kap. Förskolan\n\n1 § Ett.\n\n9 kap. Har upphävts genom lag (2025:729).\n\n"
        body += "10 kap. Grundskolan\n\n1 § Två.\n"
        statute = parse_statute(build(body))
        assert statute.chapter_designations == ["8", "9", "10"]
        assert not [p for p in statute.provisions if p.chapter == "9"]

    def test_parses_a_statute_with_no_chapters(self) -> None:
        """A statute without chapters becomes one implicit chapter."""
        statute = parse_statute(build("1 § Denna lag gäller.\n\n2 § Och även detta.\n"))
        assert statute.chapter_designations == [""]
        assert [p.paragraph for p in statute.provisions] == ["1", "2"]

    def test_chapter_sort_key_orders_letters_after_the_bare_number(self) -> None:
        """'6' sorts before '6 a', which sorts before '7'."""
        assert chapter_sort_key("6") < chapter_sort_key("6 a") < chapter_sort_key("7")

    def test_chapter_marker_line_does_not_hide_the_heading(self) -> None:
        """A chapter marker directly above a heading dates the chapter."""
        body = (
            "19 kap. Anmälan\n\n1 § Ett.\n\n"
            "/Kapitlet träder i kraft I:2027-01-02/\n"
            "19 a kap. Allvarssamtal\n\n1 § Två.\n"
        )
        statute = parse_statute(build(body))
        assert statute.chapter_designations == ["19", "19 a"]
        later = statute.find("19 a", "1")[0]
        assert later.valid_from == date(2027, 1, 2)


class TestHeadingBoundaries:
    """Section headings belong to the paragraph below them, never to the one above."""

    def test_the_next_heading_is_not_part_of_the_paragraph_above(self) -> None:
        """Skollagen 5 kap. 11 § must not end with 'Tillfällig omplacering'."""
        body = (
            "5 kap. Trygghet\n\n11 § Elevens vårdnadshavare ska informeras.\n\n"
            "Tillfällig omplacering\n\n12 § I grundskolan får en elev omplaceras.\n"
        )
        statute = parse_statute(build(body))
        eleven, twelve = statute.provisions
        assert eleven.text == "11 § Elevens vårdnadshavare ska informeras."
        assert twelve.heading == "Tillfällig omplacering"

    def test_a_heading_under_its_own_marker_is_found(self) -> None:
        """A '/Rubriken ...' line directly above a heading opens the heading's block."""
        body = (
            "3 kap. Stöd\n\n3 § Text. Lag (2025:729).\n\n"
            "/Rubriken träder i kraft I:2028-07-01/\nStandardiserade tester\n\n"
            "4 § /Träder i kraft I:2028-07-01/\nDet ska genomföras tester.\n"
        )
        statute = parse_statute(build(body))
        three, four = statute.provisions
        assert three.text == "3 § Text. Lag (2025:729)."
        assert four.heading == "Standardiserade tester"

    def test_stacked_headings_all_leave_the_paragraph_above(self) -> None:
        """A heading that ends, its replacement and a subheading stand above one paragraph."""
        body = (
            "3 kap. Stöd\n\n9 § Text.\n\n"
            "/Rubriken upphör att gälla U:2028-07-01/\nStöd i form av extra anpassningar\n\n"
            "/Rubriken träder i kraft I:2028-07-01/\nStödundervisning\n\n"
            "/Rubriken träder i kraft I:2028-07-01/\n"
            "Tillämpningsområde för bestämmelser om stödundervisning\n\n"
            "10 § Mer text.\n"
        )
        statute = parse_statute(build(body))
        nine, ten = statute.provisions
        assert nine.text == "9 § Text."
        assert ten.heading == "Stöd i form av extra anpassningar"

    def test_a_heading_under_a_bare_marker_does_not_date_the_paragraph_above(self) -> None:
        """Socialtjänstlagen 34 kap. dates a heading with '/Träder i kraft .../' alone."""
        body = (
            "34 kap. Tillsyn\n\n12 § Rapporteringen ska göras en gång per kvartal.\n"
            "Lag (2026:730).\n\n/Träder i kraft I:2027-07-01/\nBeslut om sanktionsavgift\n\n"
            "13 § /Träder i kraft I:2027-07-01/\nInspektionen ska besluta.\n"
        )
        statute = parse_statute(build(body))
        twelve, thirteen = statute.provisions
        assert twelve.text.endswith("Lag (2026:730).")
        assert twelve.valid_from is None
        assert thirteen.heading == "Beslut om sanktionsavgift"
        assert thirteen.valid_from == date(2027, 7, 1)

    def test_a_heading_without_a_blank_line_above_it_is_found(self) -> None:
        """Skollagen 27 kap. prints 'Sammansättning' directly under a finished sentence."""
        body = (
            "27 kap. Nämnder\n\n1 § Det ska finnas en nämnd,\nSkolväsendets överklagandenämnd.\n"
            "Sammansättning\n\n2 § Nämnden ska bestå av en ordförande.\n"
        )
        statute = parse_statute(build(body))
        one, two = statute.provisions
        assert one.text.endswith("Skolväsendets överklagandenämnd.")
        assert two.heading == "Sammansättning"

    def test_a_chapter_marker_is_not_part_of_the_last_paragraph_of_the_chapter_above(
        self,
    ) -> None:
        """A '/Kapitlet ...' line belongs to the chapter heading below it."""
        body = (
            "19 kap. Anmälan\n\n6 § Informationen ska lämnas genast. Lag (2025:1501).\n\n"
            "/Kapitlet träder i kraft I:2027-01-02/\n20 kap. Utredning\n\n1 § Text.\n"
        )
        statute = parse_statute(build(body))
        assert statute.provisions[0].text == "6 § Informationen ska lämnas genast. Lag (2025:1501)."


class TestWrappedHeadings:
    """Headings that take more than one line, and headings between chapters."""

    def test_a_heading_on_two_lines(self) -> None:
        """Skollagen 2 kap. 33 § must not end with the heading of 34 §."""
        body = (
            "2 kap. Huvudmän\n\n33 § Text. Lag (2024:1074).\n\n"
            "Nationellt professionsprogram för rektorer och\nannan kompetensutveckling\n\n"
            "34 § Text.\n"
        )
        above, below = parse_statute(build(body)).provisions
        assert above.text == "33 § Text. Lag (2024:1074)."
        assert below.heading == (
            "Nationellt professionsprogram för rektorer och annan kompetensutveckling"
        )

    def test_a_heading_that_ends_with_a_section_sign(self) -> None:
        """Skollagen 28 kap. has a heading that ends with '15 kap. 38 §'."""
        body = (
            "28 kap. Överklagande\n\n16 § Text.\n\n"
            "Beslut av den nämnd som avses i 15 kap. 38 §\n\n17 § Text.\n"
        )
        above, below = parse_statute(build(body)).provisions
        assert above.text == "16 § Text."
        assert below.heading == "Beslut av den nämnd som avses i 15 kap. 38 §"

    def test_a_sentence_above_an_attached_heading_stays_in_the_text(self) -> None:
        """Only the line after the finished sentence is the heading."""
        body = (
            "27 kap. Nämnden\n\n4 § Andra sakkunniga har rätt\ntill ersättning.\nJäv\n\n5 § Text.\n"
        )
        above, below = parse_statute(build(body)).provisions
        assert above.text == "4 § Andra sakkunniga har rätt\ntill ersättning."
        assert below.heading == "Jäv"

    def test_a_division_heading_is_not_part_of_the_chapter_before_it(self) -> None:
        """Socialtjänstlagen groups its chapters under 'AVDELNING ...' headings."""
        body = (
            "9 kap. Ett\n\n13 § Text.\n\nAVDELNING IV. INSATSER TILL\nENSKILDA\n\n"
            "10 kap. Två\n\n1 § Text.\n"
        )
        last, first = parse_statute(build(body)).provisions
        assert last.text == "13 § Text."
        assert (first.chapter, first.heading) == ("10", None)

    def test_a_wrapped_chapter_title_is_not_a_section_heading(self) -> None:
        """The second line of a chapter title belongs to the title."""
        body = "18 kap. Socialnämndens ansvar för\nBarns behov\n\n1 § Text.\n"
        statute = parse_statute(build(body))
        assert statute.chapters[0].title == "Socialnämndens ansvar för Barns behov"
        assert statute.provisions[0].heading is None


class TestReissuedChapters:
    """A chapter re-issued under the same designation, as skollagen 26 a kap. from 2027."""

    BODY = (
        "26 kap. Tillsyn\n\n1 § Tillsyn.\n\n"
        "/Rubriken upphör att gälla U:2027-07-01/\n26 a kap. Behandling av personuppgifter\n\n"
        "1 § /Ny beteckning 26 b kap. 1 § U:2027-07-01/\nDetta kapitel tillämpas.\n\n"
        "/Kapitlet träder i kraft I:2027-07-01/\n"
        "26 a kap. Återbetalning och återkrav av kommunala bidrag\n\n"
        "Kapitlets innehåll\n\n1 § En kommun får besluta om återkrav.\n\n"
        "/Rubriken träder i kraft I:2027-07-01/\n26 b kap. Behandling av personuppgifter\n\n"
        "1 § /Träder i kraft I:2027-07-01/\nDetta kapitel tillämpas.\n\n"
        "/Rubriken träder i kraft:2027-07-01/\nFörhållande till annan dataskyddsreglering\n\n"
        "2 § /Träder i kraft I:2027-07-01/\nBestämmelserna kompletterar förordningen.\n\n"
        "27 kap. Nämnder\n\n1 § Nämnd.\n"
    )

    def test_all_three_chapters_are_found_with_their_validity(self) -> None:
        """The old 26 a kap., the new 26 a kap. and 26 b kap. each have a heading."""
        statute = parse_statute(build(self.BODY))
        found = [(c.designation, c.valid_from, c.valid_until) for c in statute.chapters]
        assert found == [
            ("26", None, None),
            ("26 a", None, date(2027, 7, 1)),
            ("26 a", date(2027, 7, 1), None),
            ("26 b", date(2027, 7, 1), None),
            ("27", None, None),
        ]

    def test_each_date_has_one_wording_per_address(self) -> None:
        """26 a kap. 1 § changes content on 2027-07-01 with no overlap."""
        statute = parse_statute(build(self.BODY))
        dates = [date(2026, 12, 21), date(2027, 7, 1)]
        assert version_clashes(statute, dates) == []
        before = statute.in_force_on(date(2027, 6, 30))
        after = statute.in_force_on(date(2027, 7, 1))
        assert [p.text for p in before if p.chapter == "26 a"] == ["1 § Detta kapitel tillämpas."]
        assert [p.text for p in after if p.chapter == "26 a"] == [
            "1 § En kommun får besluta om återkrav."
        ]

    def test_a_heading_marker_without_its_letter_is_read(self) -> None:
        """'/Rubriken träder i kraft:2027-07-01/' leaves out the I and still dates a heading."""
        statute = parse_statute(build(self.BODY))
        two = statute.find("26 b", "2")[0]
        assert two.heading == "Förhållande till annan dataskyddsreglering"
        assert statute.find("26 b", "1")[0].text == "1 § Detta kapitel tillämpas."


class TestBackMatter:
    """Transitional provisions and annexes after the last paragraph."""

    def test_transitional_provisions_are_not_part_of_the_last_paragraph(self) -> None:
        """The body ends at the 'Övergångsbestämmelser' heading."""
        body = (
            "29 kap. Övrigt\n\n29 § Sista paragrafen.\n\n\n"
            "Övergångsbestämmelser\n\n2026:1243\n\n1. Denna lag träder i kraft. Lag (2026:1243).\n"
        )
        statute = parse_statute(build(body))
        last = statute.provisions[-1]
        assert last.text == "29 § Sista paragrafen."
        assert last.amended_by is None

    def test_an_annex_without_transitional_provisions_ends_the_body(self) -> None:
        """An annex heading alone on its line also ends the body."""
        body = (
            "1 kap. Inledning\n\n1 § Text.\n\n\n"
            "Bilaga 2 /Upphör att gälla U:2028-07-02/\n\nTabell\n\n"
            "Bilaga 5 Har upphävts genom lag (2017:620).\n"
        )
        statute = parse_statute(build(body))
        assert statute.provisions[0].text == "1 § Text."
        assert statute.provisions[0].repealed_by is None

    def test_an_annex_named_inside_a_paragraph_does_not_end_the_body(self) -> None:
        """'Bilaga 1' followed by more text on the line is not an annex heading."""
        body = "1 kap. Inledning\n\n1 § Se\n\nBilaga 1 till denna lag.\n\n2 § Mer.\n"
        statute = parse_statute(build(body))
        assert [p.paragraph for p in statute.provisions] == ["1", "2"]


class TestParagraphDetection:
    """Paragraph markers, as against cross-references that wrap onto a new line."""

    def test_rejects_wrapped_cross_references(self) -> None:
        """Wrapped fragments such as '5 d §.' and '7 § är' are not paragraphs."""
        body = (
            "1 kap. Inledning\n\n"
            "1 § Avgifter för ansökningar enligt\n"
            "5 d §. Lag (2022:1088).\n\n"
            "2 § Om kraven i 22 kap. 5 eller\n"
            "7 § är uppfyllda.\n"
        )
        statute = parse_statute(build(body))
        assert [p.paragraph for p in statute.provisions] == ["1", "2"]

    def test_reads_a_lettered_paragraph(self) -> None:
        """'13 a §' sits between '13 §' and '14 §'."""
        body = "5 kap. Test\n\n13 § Ett.\n\n13 a § Två.\n\n14 § Tre.\n"
        statute = parse_statute(build(body))
        assert [p.paragraph for p in statute.provisions] == ["13", "13 a", "14"]


class TestParagraphPrintings:
    """Paragraph markers printed in other ways than '16 a § Text'."""

    def test_a_no_break_space_in_the_designation(self) -> None:
        """Arbetsmiljölagen prints '3 a §' with a no-break space after the number."""
        body = "3 kap. Test\n\n3 § Ett.\n\n3\u00a0a § Två.\n\n4 § Tre.\n"
        statute = parse_statute(build(body))
        assert [p.paragraph for p in statute.provisions] == ["3", "3 a", "4"]
        assert statute.find("3", "3 a")[0].text == "3 a § Två."

    def test_a_validity_marker_before_the_section_sign(self) -> None:
        """Skollagen 10 kap. 16 a § has its marker between the number and the sign."""
        body = (
            "10 kap. Test\n\n16 § Ett. Lag (2025:729).\n\n"
            "16 a /Träder i kraft I:2028-07-02/ \n§ Betyg ska\ninte sättas. Lag (2026:1243).\n"
        )
        first, second = parse_statute(build(body)).provisions
        assert (first.paragraph, first.valid_from, first.amended_by) == ("16", None, "2025:729")
        assert (second.paragraph, second.valid_from) == ("16 a", date(2028, 7, 2))
        assert second.text == "16 a § Betyg ska\ninte sättas. Lag (2026:1243)."


class TestValidity:
    """Validity markers, repeals, renumbering and undetermined dates."""

    def test_reads_both_wordings_of_an_amended_paragraph(self) -> None:
        """A paragraph amended for a future date has two dated wordings."""
        body = (
            "5 kap. Trygghet\n\nTillfällig omplacering\n\n"
            "12 § /Upphör att gälla U:2028-07-01/\n"
            "En särskild undervisningsgrupp. Lag (2026:1198).\n\n"
            "12 § /Träder i kraft I:2028-07-01/\n"
            "En mindre undervisningsgrupp. Lag (2026:1242).\n"
        )
        statute = parse_statute(build(body))
        wordings = statute.find("5", "12")
        assert len(wordings) == 2
        assert wordings[0].valid_until == date(2028, 7, 1)
        assert wordings[0].amended_by == "2026:1198"
        assert wordings[1].valid_from == date(2028, 7, 1)
        assert wordings[1].amended_by == "2026:1242"

    def test_exactly_one_wording_is_in_force_on_a_given_date(self) -> None:
        """The two wordings never overlap."""
        body = (
            "5 kap. Trygghet\n\n"
            "12 § /Upphör att gälla U:2028-07-01/\nGammal text. Lag (2026:1198).\n\n"
            "12 § /Träder i kraft I:2028-07-01/\nNy text. Lag (2026:1242).\n"
        )
        statute = parse_statute(build(body))
        assert len(statute.in_force_on(date(2026, 8, 26))) == 1
        assert len(statute.in_force_on(date(2029, 1, 1))) == 1
        assert "Gammal" in statute.in_force_on(date(2026, 8, 26))[0].text
        assert "Ny text" in statute.in_force_on(date(2029, 1, 1))[0].text

    def test_reads_the_marker_form_that_carries_the_amending_act(self) -> None:
        """'/Upphör att gälla U:<date> genom lag (<sfs>)./' sets the end date."""
        body = (
            "29 kap. Övrigt\n\n"
            "28 a § /Upphör att gälla U:2028-07-01 genom lag (2026:1242)./ Text.\n"
        )
        statute = parse_statute(build(body))
        assert statute.provisions[0].valid_until == date(2028, 7, 1)

    def test_ignores_a_marker_that_dates_the_heading_not_the_provision(self) -> None:
        """A 'Rubriken' marker is stripped without dating the provision."""
        body = "29 kap. Övrigt\n\n15 § /Rubriken träder i kraft I:2027-01-01/ Text.\n"
        statute = parse_statute(build(body))
        assert statute.provisions[0].valid_from is None
        assert "Rubriken" not in statute.provisions[0].text

    def test_a_repealed_paragraph_is_never_in_force(self) -> None:
        """A paragraph carrying only 'Har upphävts genom lag' is excluded."""
        body = "29 kap. Övrigt\n\n15 § Har upphävts genom lag (2015:73).\n"
        statute = parse_statute(build(body))
        assert statute.provisions[0].repealed_by == "2015:73"
        assert not statute.provisions[0].is_in_force_on(date(2026, 8, 26))
        assert statute.in_force_on(date(2026, 8, 26)) == []

    def test_a_repeal_without_parentheses_is_a_repeal(self) -> None:
        """Skollagen 7 kap. 11 a § prints the repealing act without parentheses."""
        body = "7 kap. Skolplikt\n\n11 a § Har upphävts genom lag 2025:729\n\n12 § Text.\n"
        statute = parse_statute(build(body))
        repealed = statute.find("7", "11 a")[0]
        assert repealed.repealed_by == "2025:729"
        assert not repealed.is_in_force_on(date(2026, 12, 21))

    @pytest.mark.parametrize(
        "sentence",
        [
            "har upphävts genom lag (2000:764).",
            "Har upphävts  genom lag (2000:764).",
            "Har upphört att gälla enligt lag (2000:764).",
            "Har upphävts genom förordning (2000:764).",
        ],
    )
    def test_every_printing_of_a_repeal_is_read(self, sentence: str) -> None:
        """Arbetsmiljölagen 7 kap. 9 § opens in lower case; the rest are in other statutes."""
        statute = parse_statute(build(f"7 kap. Tillsyn\n\n9 § {sentence}\n"))
        assert statute.provisions[0].repealed_by == "2000:764"
        assert statute.in_force_on(date(2026, 8, 26)) == []

    def test_a_repeal_sentence_later_in_the_text_does_not_repeal_the_paragraph(self) -> None:
        """Only a paragraph that opens with the repeal sentence is repealed."""
        body = (
            "29 kap. Övrigt\n\n29 § Text i kraft.\n\nBilaga 5 Har upphävts genom lag (2017:620).\n"
        )
        statute = parse_statute(build(body))
        assert statute.provisions[0].repealed_by is None
        assert statute.provisions[0].is_in_force_on(date(2026, 12, 21))

    def test_a_paragraph_that_has_moved_is_not_in_force_at_its_old_address(self) -> None:
        """Skollagen 5 kap. 4 e § holds only a note that it is now 5 kap. 4 d §."""
        body = "5 kap. Trygghet\n\n4 e § Har betecknats 5 kap. 4 d § enligt lag (2026:1198).\n"
        provision = parse_statute(build(body)).provisions[0]
        assert (provision.renumbered_to, provision.renumbered_by) == ("5 kap. 4 d §", "2026:1198")
        assert not provision.is_in_force_on(date(2026, 8, 26))
        assert "har betecknats 5 kap. 4 d § enligt lag (2026:1198)" in provision.citation("", "")

    def test_an_undetermined_entry_date_is_not_treated_as_in_force(self) -> None:
        """'den dag som regeringen bestämmer' is not in force on any date."""
        body = "30 kap. Övrigt\n\n6 a § /Träder i kraft I:den dag som regeringen bestämmer/ Text.\n"
        statute = parse_statute(build(body))
        assert statute.provisions[0].entry_undetermined
        assert not statute.provisions[0].is_in_force_on(date(2030, 1, 1))

    def test_a_renumbered_paragraph_stops_being_valid_at_its_old_address(self) -> None:
        """'/Ny beteckning ... U:<date>/' ends the old address on that date."""
        body = "12 kap. Insatser\n\n7 a § /Ny beteckning 12 kap. 7 c § U:2027-01-01/ Text.\n"
        statute = parse_statute(build(body))
        provision = statute.provisions[0]
        assert provision.renumbered_to == "12 kap. 7 c §"
        assert provision.valid_until == date(2027, 1, 1)
        assert not provision.is_in_force_on(date(2027, 6, 1))

    def test_an_undetermined_end_date_is_recorded(self) -> None:
        """The wording is in force until a date the government has yet to set."""
        body = (
            "30 kap. Socialnämnd\n\n"
            "6 a § /Upphör att gälla U:den dag som regeringen bestämmer/ Text.\n"
        )
        provision = parse_statute(build(body)).provisions[0]
        assert provision.expiry_undetermined
        assert provision.is_in_force_on(date(2026, 8, 26))
        assert provision.text == "6 a § Text."
        citation = provision.citation("", "")
        assert citation.endswith("upphör att gälla den dag som regeringen bestämmer")

    @pytest.mark.parametrize(
        "marker",
        [
            "/Träder i kraft I:den dag regeringen bestämmer/",
            "/Träder i kraft I:den dag som regeringen bestämmer genom lag (2026:1654)./",
        ],
    )
    def test_every_printing_of_an_undetermined_date_is_read(self, marker: str) -> None:
        """Both forms occur in brottsbalken."""
        provision = parse_statute(build(f"4 kap. Brott\n\n6 c § {marker}\nText.\n")).provisions[0]
        assert provision.entry_undetermined
        assert provision.text == "6 c § Text."


class TestChapterLayouts:
    """Chapter headings as they are printed in statutes outside the corpus."""

    def test_a_capitalised_kap_opens_a_chapter(self) -> None:
        """Upphovsrättslagen prints '4 Kap. Upphovsrättens giltighet'."""
        statute = parse_statute(build("1 Kap. Första\n\n1 § Text.\n\n2 kap. Andra\n\n1 § Text.\n"))
        assert statute.chapter_designations == ["1", "2"]

    def test_a_title_over_three_lines_is_joined(self) -> None:
        """Offentlighets- och sekretesslagen 36 kap. ends its first line with 'och'."""
        body = (
            "36 kap. Sekretess till skydd för enskild i vissa mål och\n"
            "ärenden hos domstol, i vissa fall av medling, i ärenden om\n"
            "rättshjälp, m.m.\n\n1 § Text.\n"
        )
        chapter = parse_statute(build(body)).chapters[0]
        assert chapter.title.startswith("Sekretess till skydd")
        assert chapter.title.endswith("i ärenden om rättshjälp, m.m.")

    def test_a_title_over_four_lines_is_joined(self) -> None:
        """Offentlighets- och sekretesslagen 33 kap. has the longest title found."""
        body = (
            "33 kap. Sekretess till skydd för enskild hos\n"
            "Diskrimineringsombudsmannen, Barnombudsmannen,\n"
            "Konsumentombudsmannen och Institutet för mänskliga\n"
            "rättigheter, m.m.\n\n1 § Text.\n"
        )
        chapter = parse_statute(build(body)).chapters[0]
        assert chapter.title.startswith("Sekretess till skydd")
        assert chapter.title.endswith("Institutet för mänskliga rättigheter, m.m.")

    def test_a_chapter_can_wait_for_a_date(self) -> None:
        """Brottsbalken 27 kap. is replaced on a day the government has yet to set."""
        body = (
            "/Kapitlet upphör att gälla U:den dag som regeringen bestämmer "
            "genom lag (2026:1654)./\n"
            "27 kap. Om villkorlig dom\n\n1 § Gammal text.\n\n"
            "/Kapitlet träder i kraft I:den dag som regeringen bestämmer/\n"
            "27 kap. Om tilläggssanktioner\n\n1 § Ny text.\n"
        )
        statute = parse_statute(build(body))
        old, new = statute.find("27", "1")
        assert (old.expiry_undetermined, old.entry_undetermined) == (True, False)
        assert (new.expiry_undetermined, new.entry_undetermined) == (False, True)
        assert statute.in_force_on(date(2026, 8, 26)) == [old]

    def test_a_marker_directly_after_the_section_sign_is_read(self) -> None:
        """Socialförsäkringsbalken 5 kap. prints '11 a §/Träder i kraft I:2027-01-01/'."""
        body = "5 kap. Test\n\n11 a §/Träder i kraft I:2027-01-01/\nText.\n"
        provision = parse_statute(build(body)).provisions[0]
        assert provision.valid_from == date(2027, 1, 1)
        assert provision.text == "11 a § Text."


class TestAmendingAct:
    """The act that closes a provision."""

    @pytest.mark.parametrize(
        "act",
        ["Lag (1991:677).", "Lag ( 1991:677).", "Lag\n(1991:677).", "Lag (1991:677)"],
    )
    def test_every_printing_of_the_act_is_read(self, act: str) -> None:
        """Arbetsmiljölagen 3 kap. 10 § has a space; the rest are in other statutes."""
        statute = parse_statute(build(f"3 kap. Skyldigheter\n\n10 § Text. {act}\n"))
        assert statute.provisions[0].amended_by == "1991:677"

    def test_an_act_cited_inside_a_sentence_is_not_the_amending_act(self) -> None:
        """An act without its full stop counts only at the end of a stycke."""
        body = "3 kap. Test\n\n10 § Lag (1991:677) om skydd gäller här.\n"
        assert parse_statute(build(body)).provisions[0].amended_by is None

    def test_the_citation_names_the_kind_of_act(self) -> None:
        """A förordning is amended by a förordning."""
        body = "1 kap. Test\n\n1 § Text. Förordning (2022:1619).\n"
        citation = parse_statute(build(body)).provisions[0].citation("", "")
        assert "lydelse enligt förordning (2022:1619)" in citation


class TestHeadings:
    """Section headings above paragraphs."""

    def test_a_later_wording_inherits_the_heading_of_the_earlier_one(self) -> None:
        """Both wordings of a paragraph sit under the same heading."""
        body = (
            "5 kap. Trygghet\n\nTillfällig omplacering\n\n"
            "12 § /Upphör att gälla U:2028-07-01/\nGammal. Lag (2026:1198).\n\n"
            "12 § /Träder i kraft I:2028-07-01/\nNy. Lag (2026:1242).\n"
        )
        statute = parse_statute(build(body))
        assert [p.heading for p in statute.find("5", "12")] == [
            "Tillfällig omplacering",
            "Tillfällig omplacering",
        ]

    def test_each_wording_has_the_heading_in_force_on_its_first_day(self) -> None:
        """Skollagen 3 kap. 5 § changes heading on the day its new wording begins."""
        body = (
            "3 kap. Stöd\n\n"
            "/Rubriken upphör att gälla U:2028-07-01/\nStöd i form av extra anpassningar\n\n"
            "/Rubriken träder i kraft I:2028-07-01/\nStödundervisning\n\n"
            "/Rubriken träder i kraft I:2028-07-01/\n"
            "Tillämpningsområde för bestämmelser om stödundervisning\n\n"
            "5 § /Upphör att gälla U:2028-07-01/\nGammal. Lag (2022:146).\n\n"
            "5 § /Träder i kraft I:2028-07-01/\nNy. Lag (2026:1242).\n"
        )
        statute = parse_statute(build(body))
        assert [p.heading for p in statute.find("3", "5")] == [
            "Stöd i form av extra anpassningar",
            "Tillämpningsområde för bestämmelser om stödundervisning",
        ]

    def test_a_paragraph_in_force_does_not_inherit_a_heading_yet_to_begin(self) -> None:
        """Skollagen 29 kap. 16 § sits below 15 § and its heading, which begin in 2027."""
        body = (
            "29 kap. Övrigt\n\nTystnadsplikt\n\n14 § Fjorton.\n\n"
            "/Rubriken träder i kraft I:2027-01-01/\nRätt att ta del av handlingar\n\n"
            "15 § /Träder i kraft I:2027-01-01/\nFemton.\n\n16 § Sexton.\n"
        )
        statute = parse_statute(build(body))
        assert [p.heading for p in statute.provisions] == [
            "Tystnadsplikt",
            "Rätt att ta del av handlingar",
            "Tystnadsplikt",
        ]

    def test_a_wording_does_not_get_a_heading_that_has_stopped_applying(self) -> None:
        """A heading that ends on the first day of a wording does not cover it."""
        body = (
            "10 kap. Grundskolan\n\nUndervisning\n\n4 § Fyra.\n\n"
            "/Rubriken upphör att gälla U:2028-07-02/\nUtvecklingssamtal\n\n"
            "12 § /Upphör att gälla U:2028-07-02/\nGammal.\n\n"
            "12 § /Träder i kraft I:2028-07-02/\nNy.\n"
        )
        statute = parse_statute(build(body))
        assert [p.heading for p in statute.find("10", "12")] == [
            "Utvecklingssamtal",
            "Undervisning",
        ]

    def test_a_heading_covers_every_paragraph_until_the_next_one(self) -> None:
        """6 § has the heading above 5 §; a new chapter starts without a heading."""
        body = (
            "1 kap. Inledning\n\n4 § Fyra.\n\nUtformningen av utbildningen\n\n5 § Fem.\n\n"
            "6 § Sex.\n\nAvgifter\n\n7 § Sju.\n\n2 kap. Huvudmän\n\n1 § Ett.\n"
        )
        statute = parse_statute(build(body))
        assert [p.heading for p in statute.provisions] == [
            None,
            "Utformningen av utbildningen",
            "Utformningen av utbildningen",
            "Avgifter",
            None,
        ]

    def test_a_heading_that_ends_in_an_abbreviation(self) -> None:
        """'Varor, tjänster och bostäder m.m.' is a heading in diskrimineringslagen."""
        body = (
            "2 kap. Förbud\n\nStöd\n\n11 § Elva.\n\n"
            "Varor, tjänster och bostäder m.m.\n\n12 § Tolv.\n"
        )
        eleven, twelve = parse_statute(build(body)).provisions
        assert eleven.text == "11 § Elva."
        assert twelve.heading == "Varor, tjänster och bostäder m.m."

    def test_a_last_line_of_law_that_ends_in_an_abbreviation_is_not_a_heading(self) -> None:
        """A block with a sentence break inside it is law."""
        body = (
            "5 kap. Test\n\n1 § Ett.\n\nRegler finns i 57 kap. Här nämns ägare m.fl.\n\n2 § Två.\n"
        )
        one, two = parse_statute(build(body)).provisions
        assert one.text.endswith("m.fl.")
        assert two.heading is None

    def test_law_that_lacks_its_full_stop_is_not_a_heading(self) -> None:
        """A block that closes with its amending act belongs to the paragraph above."""
        body = "5 kap. Test\n\n1 § Ett.\n\nDetta gäller också pengar. Lag (2020:1027)\n\n2 § Två.\n"
        one, two = parse_statute(build(body)).provisions
        assert one.text.endswith("Lag (2020:1027)")
        assert two.heading is None

    def test_the_document_header_is_not_a_heading(self) -> None:
        """In a statute without chapters, 1 § can follow the header directly."""
        text = build("1 § Ett.\n").replace(
            "\n\n1 §", "\nKälla: Regeringskansliet / Lagrummet\n\n\n1 §"
        )
        assert parse_statute(text).provisions[0].heading is None


class TestText:
    """The quoted text of a provision."""

    def test_stripping_a_marker_does_not_strand_the_designation(self) -> None:
        """The designation is rejoined with the body once the marker is gone."""
        body = "5 kap. Test\n\n12 § /Upphör att gälla U:2028-07-01/\nBrödtext här.\n"
        statute = parse_statute(build(body))
        assert statute.provisions[0].text.startswith("12 § Brödtext här.")

    def test_flat_text_joins_soft_wraps_but_keeps_stycken(self) -> None:
        """Soft wraps become spaces; blank lines between stycken stay."""
        provision = Provision(
            chapter="5",
            chapter_title="Trygghet",
            paragraph="12",
            text="12 § undervisning i en särskild\nundervisningsgrupp enligt\n\nAndra stycket.",
        )
        assert "en särskild undervisningsgrupp" in provision.flat_text
        assert provision.flat_text.count("\n\n") == 1


class TestCitation:
    """Citation strings built from a provision."""

    def test_citation_names_chapter_paragraph_act_and_validity(self) -> None:
        """A citation carries address, statute, amending act and validity."""
        provision = Provision(
            chapter="5",
            chapter_title="Trygghet",
            paragraph="12",
            text="12 § Text.",
            amended_by="2026:1198",
            valid_until=date(2028, 7, 1),
        )
        assert provision.citation("skollagen", "2010:800") == (
            "5 kap. 12 § skollagen (2010:800), lydelse enligt lag (2026:1198), "
            "upphör att gälla 2028-07-01"
        )

    def test_the_cited_dates_match_the_days_in_force(self) -> None:
        """'Upphör att gälla' names the first day out of force, 'i kraft fr.o.m.' the first in."""
        earlier = Provision(
            chapter="5",
            chapter_title="Trygghet",
            paragraph="12",
            text="12 § Särskild undervisningsgrupp.",
            valid_until=date(2028, 7, 1),
        )
        later = earlier.model_copy(
            update={
                "text": "12 § Mindre undervisningsgrupp.",
                "valid_from": date(2028, 7, 1),
                "valid_until": None,
            }
        )
        assert earlier.citation("skollagen", "2010:800").endswith("upphör att gälla 2028-07-01")
        assert later.citation("skollagen", "2010:800").endswith("i kraft fr.o.m. 2028-07-01")
        assert earlier.is_in_force_on(date(2028, 6, 30))
        assert not earlier.is_in_force_on(date(2028, 7, 1))
        assert later.is_in_force_on(date(2028, 7, 1))
        assert not later.is_in_force_on(date(2028, 6, 30))

    def test_citation_names_the_repealing_act(self) -> None:
        """A repealed provision is cited with the act that repealed it."""
        provision = Provision(
            chapter="7",
            chapter_title="Skolplikt",
            paragraph="11 a",
            text="11 a § Har upphävts genom lag 2025:729",
            repealed_by="2025:729",
        )
        assert provision.citation("Skollag", "2010:800") == (
            "7 kap. 11 a § Skollag (2010:800), upphävd genom lag (2025:729)"
        )

    def test_citation_omits_the_chapter_for_a_chapterless_statute(self) -> None:
        """A statute without chapters is cited by paragraph alone."""
        provision = Provision(chapter="", chapter_title="", paragraph="5", text="5 § Text.")
        assert provision.citation("förvaltningslagen", "2017:900") == (
            "5 § förvaltningslagen (2017:900)"
        )


class TestFindChapterStarts:
    """The scan that locates chapter headings."""

    def test_returns_line_designation_and_title(self) -> None:
        """Each start carries its line, designation and title."""
        lines = build("5 kap. Trygghet och studiero\n\n1 § Text.\n").split("\n")
        starts = find_chapter_starts(lines)
        assert len(starts) == 1
        assert starts[0].designation == "5"
        assert starts[0].title == "Trygghet och studiero"
