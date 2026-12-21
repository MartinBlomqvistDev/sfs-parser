# Pin statute texts for the benchmark: normalise line endings to LF, gzip each
# text without a timestamp so the archive is byte-stable, and print the manifest
# entry with its SHA-256. This is how benchmark/corpus was produced.

import argparse
import gzip
from pathlib import Path

from benchmark.corpus import CORPUS_DIR, text_sha256
from sfs_parser import parse_statute


def pin(source: Path, corpus_dir: Path) -> str:
    """Write one cached statute text into the corpus and describe it.

    Args:
        source: A cached text file named 'sfs-YYYY-NNN.text'.
        corpus_dir: The corpus directory to write the gzipped text into.

    Returns:
        A YAML fragment for the manifest, without short title and retrieval date,
        which only a person can supply.
    """
    text = source.read_bytes().decode("utf-8").replace("\r\n", "\n")
    statute = parse_statute(text)
    target = corpus_dir / f"{source.name}.gz"
    target.write_bytes(gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0))
    slug = statute.sfs_number.replace(":", "-")
    return (
        f'  - sfs_number: "{statute.sfs_number}"\n'
        f'    amended_through: "{statute.amended_through}"\n'
        f"    source_url: https://data.riksdagen.se/dokument/sfs-{slug}.text\n"
        f"    file: {target.name}\n"
        f"    sha256: {text_sha256(text)}\n"
    )


def main() -> None:
    """Pin every cached statute text given on the command line."""
    parser = argparse.ArgumentParser(description="Pin statute texts for the benchmark")
    parser.add_argument("sources", nargs="+", type=Path, help="Cached sfs-YYYY-NNN.text files")
    parser.add_argument("--corpus-dir", type=Path, default=CORPUS_DIR)
    args = parser.parse_args()
    args.corpus_dir.mkdir(parents=True, exist_ok=True)
    for source in args.sources:
        print(pin(source, args.corpus_dir))


if __name__ == "__main__":
    main()
