# Tests for the command line, run on skollagen from the pinned corpus placed in a
# temporary cache, so no test touches the network. The lookup tests use the
# example the project is built around: 5 kap. 12 § changes 'särskild' to
# 'mindre' undervisningsgrupp on 2028-07-01.

import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from benchmark.corpus import load_manifest, read_pinned
from sfs_parser import cli, commands
from sfs_parser.address import Address
from sfs_parser.export import COLUMNS
from sfs_parser.fetch import cache_path
from sfs_parser.settings import Settings


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    """Write the pinned skollagen to a temporary cache directory.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The cache directory.
    """
    entry = next(e for e in load_manifest() if e.sfs_number == "2010:800")
    cache_path("2010:800", tmp_path).write_bytes(read_pinned(entry).encode("utf-8"))
    return tmp_path


def run(cache: Path, *arguments: str) -> int:
    """Run the command line against the temporary cache.

    Args:
        cache: The cache directory.
        *arguments: The command and its arguments.

    Returns:
        The exit code.
    """
    return cli.main(["--cache-dir", str(cache), *arguments])


class TestLookup:
    """`sfs-parser lookup`."""

    def test_quotes_the_wording_in_force_before_the_change(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """On 2028-06-30 the old wording, with 'särskild', is in force."""
        assert run(cache, "lookup", "2010:800", "5 kap. 12 §", "--date", "2028-06-30") == 0
        output = " ".join(capsys.readouterr().out.split())
        assert "upphör att gälla 2028-07-01" in output
        assert "särskild undervisningsgrupp" in output
        assert "mindre undervisningsgrupp" not in output

    def test_quotes_the_wording_in_force_after_the_change(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """On 2028-07-01 the new wording, with 'mindre', is in force."""
        assert run(cache, "lookup", "2010:800", "5 kap. 12 §", "--date", "2028-07-01") == 0
        output = " ".join(capsys.readouterr().out.split())
        assert "i kraft fr.o.m. 2028-07-01" in output
        assert "mindre undervisningsgrupp" in output
        assert "särskild undervisningsgrupp" not in output

    def test_says_plainly_when_a_paragraph_is_not_in_force(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A repealed paragraph is reported as not in force, with its repealing act."""
        assert run(cache, "lookup", "2010:800", "7 kap. 11 a §", "--date", "2028-07-01") == 0
        output = capsys.readouterr().out
        assert "7 kap. 11 a § Skollag (2010:800) is not in force on 2028-07-01." in output
        assert "upphävd genom lag (2025:729)" in output

    def test_warns_that_a_past_date_may_lack_its_wording(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Riksdagen removes wordings that have stopped applying, so past dates get a note."""
        run(cache, "lookup", "2010:800", "5 kap. 12 §", "--date", "2020-01-01")
        assert "may be missing from this text" in capsys.readouterr().out

    def test_does_not_say_a_wording_was_in_force_when_its_first_day_is_unknown(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Lag (2026:1198) is from 2026, but the text does not state when its wording began."""
        run(cache, "lookup", "2010:800", "5 kap. 12 §", "--date", "2026-01-15")
        output = capsys.readouterr().out
        assert "which may be after 2026-01-15." in output
        assert "In force on 2026-01-15." not in output

    def test_a_wording_is_not_quoted_for_a_year_before_its_act(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Skollagen was issued in 2010, so none of its wordings applied in 1990."""
        assert run(cache, "lookup", "2010:800", "7 kap. 3 §", "--date", "1990-01-01") == 0
        output = capsys.readouterr().out
        assert "does not hold any wording of 7 kap. 3 § Skollag (2010:800)" in output
        assert "In force on 1990-01-01" not in output

    def test_an_address_that_does_not_exist_exits_1(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Asking for a paragraph the statute lacks is an error."""
        assert run(cache, "lookup", "2010:800", "5 kap. 99 §") == 1
        assert "has no 5 kap. 99 §" in capsys.readouterr().out

    def test_a_malformed_address_is_refused_by_the_argument_parser(self, cache: Path) -> None:
        """'kap 5' is not an address, and argparse exits with code 2."""
        with pytest.raises(SystemExit) as raised:
            run(cache, "lookup", "2010:800", "kap 5")
        assert raised.value.code == 2

    def test_a_malformed_sfs_number_is_refused(self, cache: Path) -> None:
        """An SFS number must be YYYY:NNN."""
        with pytest.raises(SystemExit) as raised:
            run(cache, "lookup", "2010-800", "5 kap. 12 §")
        assert raised.value.code == 2


class TestParseAndExport:
    """`sfs-parser parse` and `sfs-parser export`."""

    def test_parse_reports_structure_and_invariants(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The pinned skollagen parses to 32 chapters and 1,203 provisions, all invariants clean."""
        assert run(cache, "parse", "2010:800") == 0
        output = capsys.readouterr().out
        assert "32 chapters, 1203 provisions" in output
        assert "gaps 0, clashes 0" in output

    def test_parse_fails_on_a_text_without_provisions(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Nothing to check is not the same as nothing wrong."""
        text = "Lag (2020:1)\n\nSFS nr: 2020:1\n\nArt. 1. Text.\n"
        cache_path("2020:1", cache).write_bytes(text.encode("utf-8"))
        assert run(cache, "parse", "2020:1") == 1
        assert "No provisions found" in capsys.readouterr().out

    def test_parse_tests_every_date_a_wording_changes(
        self, cache: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Two wordings that overlap only in 2090 are found whatever the date of the run."""
        text = (
            "Lag (2020:1)\n\nSFS nr: 2020:1\n\n1 kap. Test\n\n"
            "1 § /Träder i kraft I:2090-01-01/\nText A.\n\n"
            "1 § /Träder i kraft I:2090-07-01/\nText B.\n"
        )
        cache_path("2020:1", cache).write_bytes(text.encode("utf-8"))
        assert run(cache, "parse", "2020:1") == 1
        assert "clashes: 2090-07-01: 1 kap. 1 §" in capsys.readouterr().out

    def test_export_jsonl_writes_one_row_per_wording(self, cache: Path, tmp_path: Path) -> None:
        """Every wording becomes one JSON object with the documented columns."""
        output = tmp_path / "skollagen.jsonl"
        assert run(cache, "export", "2010:800", "--output", str(output)) == 0
        rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
        assert len(rows) == 1203
        assert tuple(rows[0]) == COLUMNS
        changed = [r for r in rows if r["chapter"] == "5" and r["paragraph"] == "12"]
        assert [(r["valid_from"], r["valid_to"]) for r in changed] == [
            (None, "2028-07-01"),
            ("2028-07-01", None),
        ]

    def test_export_parquet_writes_the_same_rows(self, cache: Path, tmp_path: Path) -> None:
        """The Parquet file holds the same rows and columns."""
        output = tmp_path / "skollagen.parquet"
        assert run(cache, "export", "2010:800", "--format", "parquet", "--output", str(output)) == 0
        table = pq.read_table(output)
        assert table.num_rows == 1203
        assert tuple(table.column_names) == COLUMNS


async def fake_fetch(sfs_number: str, settings: Settings) -> Path:
    """Stand in for the download by writing a small statute to the cache.

    Args:
        sfs_number: The SFS number asked for.
        settings: Settings holding the cache directory.

    Returns:
        The written path.
    """
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(sfs_number, settings.cache_dir)
    header = f"Testlag ({sfs_number})\n\nSFS nr:     {sfs_number}\nÄndrad:     t.o.m. SFS 2026:1\n"
    target.write_bytes((header + "\n1 § Text.\n").encode("utf-8"))
    return target


async def failed_fetch(sfs_number: str, settings: Settings) -> Path:
    """Stand in for a download that riksdagen refuses.

    Args:
        sfs_number: The SFS number asked for.
        settings: The settings, which are ignored.

    Raises:
        ValueError: Always.
    """
    raise ValueError(f"no text for {sfs_number}")


def test_a_failed_download_gives_one_line_and_exit_code_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The reason goes to standard error, without a traceback."""
    monkeypatch.setattr(commands, "fetch_to_cache", failed_fetch)
    assert run(tmp_path, "fetch", "2017:901") == 1
    assert capsys.readouterr().err == "sfs-parser: no text for 2017:901\n"


def test_fetch_reports_what_it_cached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`fetch` names the statute, its consolidation and where it was written."""
    monkeypatch.setattr(commands, "fetch_to_cache", fake_fetch)
    assert run(tmp_path, "fetch", "2017:900") == 0
    output = capsys.readouterr().out
    assert "Fetched Testlag (2017:900), t.o.m. SFS 2026:1" in output


@pytest.mark.parametrize(
    ("text", "chapter", "paragraph"),
    [("5 kap. 12 §", "5", "12"), ("26 a kap. 1 §", "26 a", "1"), ("49 §", "", "49")],
)
def test_addresses_parse(text: str, chapter: str, paragraph: str) -> None:
    """Chapter and paragraph designations, with and without letters and chapters."""
    parsed = Address.parse(text)
    assert (parsed.chapter, parsed.paragraph) == (chapter, paragraph)
    assert parsed.label == text
