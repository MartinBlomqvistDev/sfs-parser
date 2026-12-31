# Unit tests for the acts behind the coming changes, on the pinned text of
# skollagen. The page tells readers when a change begins to be used, so every such
# statement must rest on a quote that is still in the act's transitional provisions.
# The pinned text is older than two of the acts; the site build checks those.

from datetime import date
from pathlib import Path

import pytest

from benchmark.corpus import load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry
from scripts import build_site_data
from scripts.coming_acts import load_coming_acts, missing_quotes
from sfs_parser import parse_statute
from sfs_parser.settings import Settings
from sfs_parser.transitional import transitional_provisions

READ_ON = date(2026, 12, 31)
NEWER_THAN_THE_PINNED_TEXT = {"2026:1634", "2026:1636"}


@pytest.fixture(scope="module")
def skollagen() -> str:
    """The pinned text of skollagen."""
    return read_pinned(next(e for e in load_manifest() if e.sfs_number == "2010:800"))


def test_every_quote_is_in_the_transitional_provisions(skollagen: str) -> None:
    """The quotes are in the text, and each one that disappears is reported."""
    acts = [entry for entry in load_coming_acts() if entry.act not in NEWER_THAN_THE_PINNED_TEXT]
    provisions = transitional_provisions(skollagen)
    assert missing_quotes(acts, provisions) == []
    provisions["2026:1244"] = "1. Denna lag träder i kraft den 1 juli 2030."
    assert len(missing_quotes(acts, provisions)) == 2


def test_every_statement_about_use_has_a_quote() -> None:
    """An entry says when its changes are used only when it quotes a source."""
    assert all(bool(entry.used) == bool(entry.sources) for entry in load_coming_acts())


def test_every_act_behind_a_coming_change_has_an_entry(skollagen: str) -> None:
    """No act that begins after the day of the reading is missing, and none is extra."""
    coming = {
        provision.amended_by
        for provision in parse_statute(skollagen).provisions
        if provision.valid_from is not None and provision.valid_from > READ_ON
    }
    assert {entry.act for entry in load_coming_acts()} == coming | NEWER_THAN_THE_PINNED_TEXT


def test_a_quote_that_has_left_the_text_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The site build stops and names the quote."""

    async def pinned_texts(corpus: list[CorpusEntry], settings: Settings) -> list[str]:
        return [read_pinned(entry) for entry in corpus]

    entry = load_coming_acts()[0].model_copy(update={"sources": ["En annan bestämmelse."]})
    monkeypatch.setattr(build_site_data, "fetch_current", pinned_texts)
    monkeypatch.setattr(build_site_data, "load_coming_acts", lambda: [entry])
    assert build_site_data.build(tmp_path, READ_ON) == 1
    assert "En annan bestämmelse." in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []
