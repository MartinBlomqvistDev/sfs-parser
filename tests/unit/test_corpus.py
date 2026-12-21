# Unit tests for the pinned benchmark corpus: the manifest lists files that exist,
# every committed text matches its checksum, and a text that does not match is
# refused rather than benchmarked.

import gzip
from pathlib import Path

import pytest

from benchmark.corpus import CORPUS_DIR, load_manifest, read_pinned
from benchmark.corpus_entry import CorpusEntry


def test_every_pinned_text_matches_its_checksum() -> None:
    """All six committed texts verify and use LF line endings only."""
    entries = load_manifest()
    assert len(entries) == 6
    for entry in entries:
        text = read_pinned(entry)
        assert "\r" not in text


def test_a_text_that_does_not_match_its_checksum_is_refused(tmp_path: Path) -> None:
    """An altered text fails loudly instead of changing the result."""
    original = load_manifest()[0]
    altered = gzip.decompress((CORPUS_DIR / original.file).read_bytes()) + b"x"
    (tmp_path / original.file).write_bytes(gzip.compress(altered, mtime=0))
    with pytest.raises(ValueError, match="does not match"):
        read_pinned(original, tmp_path)


def test_manifest_entries_are_validated() -> None:
    """An entry without its checksum is rejected."""
    with pytest.raises(ValueError, match="sha256"):
        CorpusEntry.model_validate(
            {
                "sfs_number": "2010:800",
                "short_title": "skollagen",
                "amended_through": "2026:1621",
                "source_url": "https://data.riksdagen.se/dokument/sfs-2010-800.text",
                "retrieved": "2026-08-27",
                "file": "sfs-2010-800.text.gz",
            }
        )
