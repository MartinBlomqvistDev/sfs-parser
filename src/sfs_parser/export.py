# Export a parsed statute as one row per wording, the shape of a slowly changing
# dimension of type 2: a paragraph that changes wording on a date gets one row
# per wording, each with its own validity interval. JSON Lines needs nothing
# extra; Parquet needs the optional pyarrow dependency.

import json
from pathlib import Path

from sfs_parser.statute import Statute

Row = dict[str, str | bool | None]

COLUMNS = (
    "sfs_number",
    "statute_title",
    "amended_through",
    "chapter",
    "chapter_title",
    "paragraph",
    "heading",
    "text",
    "amended_by",
    "repealed_by",
    "renumbered_to",
    "renumbered_by",
    "valid_from",
    "valid_to",
    "valid_from_undetermined",
    "valid_to_undetermined",
)

# Every column is a nullable string except these, which are always true or false.
BOOLEAN_COLUMNS = ("valid_from_undetermined", "valid_to_undetermined")


def export_rows(statute: Statute) -> list[Row]:
    """Turn every provision into one row.

    ``valid_from`` is the first day a wording is in force and ``valid_to`` the
    first day it no longer is, so the interval is half-open. Either is empty
    when the text gives no date. A wording without ``valid_from`` had begun to
    apply when the text was consolidated, on a day the text does not state. The
    exception is a wording that enters into force on a day the government has
    yet to set: ``valid_from_undetermined`` is then true, and it is not in force
    on any date. Nor is a paragraph with ``repealed_by`` or ``renumbered_by``
    set. A wording without ``valid_to`` has no end date in the text;
    ``valid_to_undetermined`` is true when the government has yet to set one.

    Args:
        statute: The parsed statute.

    Returns:
        One row per wording, in document order, with the keys in ``COLUMNS``.
    """
    return [
        {
            "sfs_number": statute.sfs_number,
            "statute_title": statute.title,
            "amended_through": statute.amended_through,
            "chapter": provision.chapter,
            "chapter_title": provision.chapter_title,
            "paragraph": provision.paragraph,
            "heading": provision.heading,
            "text": provision.text,
            "amended_by": provision.amended_by,
            "repealed_by": provision.repealed_by,
            "renumbered_to": provision.renumbered_to,
            "renumbered_by": provision.renumbered_by,
            "valid_from": provision.valid_from.isoformat() if provision.valid_from else None,
            "valid_to": provision.valid_until.isoformat() if provision.valid_until else None,
            "valid_from_undetermined": provision.entry_undetermined,
            "valid_to_undetermined": provision.expiry_undetermined,
        }
        for provision in statute.provisions
    ]


def write_jsonl(rows: list[Row], path: Path) -> None:
    """Write rows as JSON Lines, UTF-8, one object per line.

    Args:
        rows: The rows to write.
        path: The output file.
    """
    lines = (json.dumps(row, ensure_ascii=False) for row in rows)
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def write_parquet(rows: list[Row], path: Path) -> None:
    """Write rows as a Parquet file: nullable strings and two boolean columns.

    Args:
        rows: The rows to write.
        path: The output file.

    Raises:
        RuntimeError: If pyarrow is not installed.
    """
    # pyarrow is an optional dependency, so it is imported only when it is needed.
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as error:
        raise RuntimeError("Parquet export needs pyarrow: install sfs-parser[parquet]") from error
    schema = pa.schema(
        [(column, pa.bool_() if column in BOOLEAN_COLUMNS else pa.string()) for column in COLUMNS]
    )
    table = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(table, path)
