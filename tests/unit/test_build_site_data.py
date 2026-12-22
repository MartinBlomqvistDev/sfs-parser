# Unit tests for the script that builds the demo site's data, with the download
# replaced by the pinned texts. The page trusts these files, so a text with a
# violation must write nothing.

import json
from datetime import date
from pathlib import Path

import pytest

from benchmark.corpus import read_pinned
from benchmark.corpus_entry import CorpusEntry
from scripts import build_site_data
from sfs_parser.settings import Settings


async def pinned_texts(corpus: list[CorpusEntry], settings: Settings) -> list[str]:
    """Stand in for the download with the pinned texts.

    Args:
        corpus: The statutes to return.
        settings: Unused; the real download needs it.

    Returns:
        The pinned text of every statute, in corpus order.
    """
    return [read_pinned(entry) for entry in corpus]


async def damaged_texts(corpus: list[CorpusEntry], settings: Settings) -> list[str]:
    """Stand in for a download where 2 § of every statute has lost its section sign.

    Args:
        corpus: The statutes to return.
        settings: Unused; the real download needs it.

    Returns:
        The damaged texts, in corpus order.
    """
    return [read_pinned(entry).replace("\n2 § ", "\n2 ") for entry in corpus]


def test_writes_an_index_and_one_export_per_statute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The index dates the text and names a file that exists for each statute."""
    monkeypatch.setattr(build_site_data, "fetch_current", pinned_texts)
    assert build_site_data.build(tmp_path, date(2026, 12, 22)) == 0
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert index["fetched"] == "2026-12-22"
    assert len(index["statutes"]) == 6
    assert all((tmp_path / statute["file"]).exists() for statute in index["statutes"])
    skollagen = next(s for s in index["statutes"] if s["sfs_number"] == "2010:800")
    assert len(skollagen["chapters"]) == 32


def test_a_violation_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The build fails and names the paragraph that is missing."""
    monkeypatch.setattr(build_site_data, "fetch_current", damaged_texts)
    assert build_site_data.build(tmp_path, date(2026, 12, 22)) == 1
    assert "gaps" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []
