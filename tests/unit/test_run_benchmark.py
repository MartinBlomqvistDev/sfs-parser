# Unit tests for the benchmark runner's current-text mode, with the download
# replaced by the pinned texts so the test needs no network. The report must name
# the date of the run and test that date as well as the configured ones.

from datetime import date

import pytest

import benchmark.run_benchmark as run_benchmark
from benchmark.corpus import load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry
from sfs_parser.settings import Settings

_CONFIG = {"ground_truth_statute": "2010:800", "probe_dates": ["2026-08-26"]}


async def pinned_texts(corpus: list[CorpusEntry], settings: Settings) -> list[str]:
    """Stand in for the download with the pinned texts.

    Args:
        corpus: The statutes to return.
        settings: Unused; the real download needs it.

    Returns:
        The pinned text of every statute, in corpus order.
    """
    return [read_pinned(entry) for entry in corpus]


def test_current_mode_reports_the_run_date_and_passes_on_clean_text(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The report is dated, tests today and exits 0 when no invariant fails."""
    monkeypatch.setattr(run_benchmark, "fetch_current", pinned_texts)
    code = run_benchmark.run_current(load_manifest(), _CONFIG, date(2026, 12, 21))
    output = capsys.readouterr().out
    assert code == 0
    assert "## Current text, fetched 2026-12-21" in output
    assert "Dates tested for clashes and repeals: 2026-12-21, 2026-08-26." in output
    assert "| skollagen (2010:800) | 2026:1621 |" in output


def test_current_mode_does_not_run_the_ground_truth(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ground truth describes one pinned consolidation, so it is left out."""
    monkeypatch.setattr(run_benchmark, "fetch_current", pinned_texts)
    run_benchmark.run_current(load_manifest(), _CONFIG, date(2026, 12, 21))
    assert "Ground truth" not in capsys.readouterr().out
