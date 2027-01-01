# Build the data behind the demo site: fetch today's text of the six statutes,
# check every invariant and write each statute's export, one row per wording, to
# site/data/ together with an index. The index also carries the transitional
# provisions and the wordings that are in force before they are applied. support.json
# is for the page on support for pupils. A text that violates an invariant, or has
# changed where the YAML files describe it, stops the build, so the site keeps its
# previous data instead of showing an error.

import argparse
import asyncio
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from benchmark.corpus import load_manifest
from benchmark.corpus_entry import CorpusEntry
from benchmark.current import fetch_current
from scripts.application_dates import (
    ApplicationDate,
    load_application_dates,
    missing_sources,
    notices,
)
from scripts.coming_acts import ComingAct, load_coming_acts, missing_quotes
from scripts.support_rules import STATUTE as SUPPORT_STATUTE
from scripts.support_rules import current_rules, outdated, support_page
from sfs_parser import Statute, parse_statute
from sfs_parser.export import export_rows, write_jsonl
from sfs_parser.invariants import all_violations, change_dates
from sfs_parser.settings import load_settings
from sfs_parser.transitional import transitional_provisions

DEFAULT_OUTPUT = Path(__file__).parent.parent / "site" / "data"


def index_entry(
    entry: CorpusEntry,
    statute: Statute,
    file: str,
    provisions: dict[str, str],
    dates: list[ApplicationDate],
    coming: list[ComingAct],
    today: date,
) -> dict[str, object]:
    """Describe one statute for the site's menus.

    A chapter that is re-issued on a date appears twice in the statute and once
    here, with both titles.

    Args:
        entry: The statute's manifest entry, for its short title.
        statute: The parsed statute.
        file: Name of the export file.
        provisions: The statute's transitional provisions by act.
        dates: The statute's entries in application_dates.yaml.
        coming: The statute's entries in coming_acts.yaml.
        today: The date of the run.

    Returns:
        The statute's entry in index.json.
    """
    titles: dict[str, list[str]] = {}
    for chapter in statute.chapters:
        known = titles.setdefault(chapter.designation, [])
        if chapter.title not in known:
            known.append(chapter.title)
    marked = notices(dates, statute, today)
    acts = {p.amended_by for p in statute.provisions} | {notice.act for notice in marked}
    return {
        "sfs_number": statute.sfs_number,
        "short_title": entry.short_title,
        "amended_through": statute.amended_through,
        "file": file,
        "chapters": [
            {"designation": designation, "title": " / ".join(names)}
            for designation, names in titles.items()
            if designation
        ],
        "transitional": {act: provisions[act] for act in provisions if act in acts},
        "notices": [notice.model_dump(mode="json") for notice in marked],
        "coming": [entry.model_dump(include={"act", "topic", "used"}) for entry in coming],
    }


def build(output: Path, today: date) -> int:
    """Fetch, check and export every statute, then write the index.

    Args:
        output: Directory for the data files.
        today: The date of the run, printed on the site as the date of the text.

    Returns:
        Exit code 0, or 1 when a statute violates an invariant or has changed where
        the YAML files describe it, and nothing is written.
    """
    corpus = load_manifest()
    texts = asyncio.run(fetch_current(corpus, load_settings()))
    statutes = [parse_statute(text) for text in texts]
    provisions = [transitional_provisions(text) for text in texts]
    dates = [
        [d for d in load_application_dates() if d.statute == entry.sfs_number] for entry in corpus
    ]
    coming = [[a for a in load_coming_acts() if a.statute == entry.sfs_number] for entry in corpus]
    support = current_rules(today)
    failures = [
        f"{entry.short_title}: {name.lower()}: {item}"
        for entry, statute in zip(corpus, statutes, strict=True)
        for name, found in all_violations(statute, [today, *change_dates(statute)]).items()
        for item in found
    ]
    failures += [
        f"{entry.short_title}: {item}"
        for entry, entries, acts, texts_by_act in zip(
            corpus, dates, coming, provisions, strict=True
        )
        for item in missing_sources(entries, texts_by_act) + missing_quotes(acts, texts_by_act)
    ]
    failures += [
        f"{statute.sfs_number}: {item}"
        for statute in statutes
        if statute.sfs_number == SUPPORT_STATUTE
        for item in outdated(support, statute)
    ]
    if failures:
        print("\n".join(failures))
        return 1

    output.mkdir(parents=True, exist_ok=True)
    index = []
    for entry, statute, entries, acts, texts_by_act in zip(
        corpus, statutes, dates, coming, provisions, strict=True
    ):
        file = f"sfs-{statute.sfs_number.replace(':', '-')}.jsonl"
        write_jsonl(export_rows(statute), output / file)
        index.append(index_entry(entry, statute, file, texts_by_act, entries, acts, today))
    document = {"fetched": today.isoformat(), "statutes": index}
    (output / "index.json").write_bytes(json.dumps(document, ensure_ascii=False).encode("utf-8"))
    (output / "support.json").write_bytes(
        json.dumps(support_page(support), ensure_ascii=False).encode("utf-8")
    )
    print(f"Wrote {sum(len(s.provisions) for s in statutes)} wordings to {output}")
    return 0


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Build the data behind the demo site")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(build(args.output, datetime.now(tz=UTC).astimezone().date()))


if __name__ == "__main__":
    main()
