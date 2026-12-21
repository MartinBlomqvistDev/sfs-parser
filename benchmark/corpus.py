# Read the pinned benchmark corpus: the manifest and the gzipped statute texts it
# lists. Every text is checked against its SHA-256 before it is parsed, so the
# benchmark can only report on the exact text the manifest names.

import gzip
import hashlib
from pathlib import Path

import yaml

from benchmark.corpus_entry import CorpusEntry

CORPUS_DIR = Path(__file__).parent / "corpus"
MANIFEST = CORPUS_DIR / "manifest.yaml"


def text_sha256(text: str) -> str:
    """Return the SHA-256 of a text encoded as UTF-8.

    Args:
        text: The statute text with LF line endings.

    Returns:
        The hex digest.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_manifest(path: Path = MANIFEST) -> list[CorpusEntry]:
    """Load the list of pinned statutes.

    Args:
        path: The manifest file.

    Returns:
        One entry per statute, in manifest order.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [CorpusEntry.model_validate(item) for item in raw["statutes"]]


def read_pinned(entry: CorpusEntry, corpus_dir: Path = CORPUS_DIR) -> str:
    """Read one pinned statute text and verify its checksum.

    Args:
        entry: The manifest entry.
        corpus_dir: Directory holding the gzipped texts.

    Returns:
        The statute text with LF line endings.

    Raises:
        ValueError: If the text does not match the checksum in the manifest.
    """
    with gzip.open(corpus_dir / entry.file, "rt", encoding="utf-8", newline="") as handle:
        text = handle.read()
    digest = text_sha256(text)
    if digest != entry.sha256:
        raise ValueError(f"{entry.file}: SHA-256 {digest} does not match the manifest")
    return text
