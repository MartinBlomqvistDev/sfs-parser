# Fetch the consolidation riksdagen serves today for every statute in the pinned
# corpus. The pinned texts make the result reproducible; these show whether the
# invariants still hold on the text a user of the parser would get now.

import asyncio

import httpx

from benchmark.corpus_entry import CorpusEntry
from sfs_parser.fetch import fetch_statute
from sfs_parser.settings import Settings


async def fetch_current(corpus: list[CorpusEntry], settings: Settings) -> list[str]:
    """Download today's text of every statute in the corpus, concurrently.

    Args:
        corpus: The pinned statutes, used for their SFS numbers.
        settings: Settings holding base URL and timeout.

    Returns:
        One text per statute, in corpus order.
    """
    async with httpx.AsyncClient(timeout=settings.timeout_seconds) as client:
        requests = [fetch_statute(entry.sfs_number, settings, client) for entry in corpus]
        return list(await asyncio.gather(*requests))
