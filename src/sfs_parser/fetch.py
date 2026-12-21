# Fetch consolidated SFS text from riksdagen's open document API and cache it
# locally. One statute is one HTTP GET of a plain-text document. The HTTP client
# can be passed in, so tests run against a mock transport without the network.

import logging
from pathlib import Path

import httpx

from sfs_parser import patterns
from sfs_parser.settings import Settings

logger = logging.getLogger(__name__)


def document_url(sfs_number: str, settings: Settings) -> str:
    """Build the plain-text document URL for an SFS number.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form, e.g. '2010:800'.
        settings: Settings holding the API's base URL.

    Returns:
        The absolute URL of the consolidated plain-text document.
    """
    slug = sfs_number.replace(":", "-")
    return f"{str(settings.base_url).rstrip('/')}/sfs-{slug}.text"


def cache_path(sfs_number: str, cache_dir: Path) -> Path:
    """Return the file a statute is cached in.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form.
        cache_dir: The cache directory.

    Returns:
        The path ``<cache_dir>/sfs-YYYY-NNN.text``.
    """
    return cache_dir / f"sfs-{sfs_number.replace(':', '-')}.text"


def http_client(settings: Settings) -> httpx.AsyncClient:
    """Create the HTTP client every download uses.

    Args:
        settings: Settings holding the timeout.

    Returns:
        A client with the configured timeout that follows redirects.
    """
    return httpx.AsyncClient(timeout=settings.timeout_seconds, follow_redirects=True)


async def fetch_statute(
    sfs_number: str, settings: Settings, client: httpx.AsyncClient | None = None
) -> str:
    """Download the consolidated text of one statute.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form.
        settings: Settings holding base URL and timeout.
        client: An HTTP client to use; a new one is created and closed when None.

    Returns:
        The full document text.

    Raises:
        httpx.HTTPStatusError: If riksdagen returns a non-2xx status.
    """
    url = document_url(sfs_number, settings)
    if client is None:
        async with http_client(settings) as own_client:
            response = await own_client.get(url)
    else:
        response = await client.get(url)
    response.raise_for_status()
    logger.info("Fetched %s (%d characters)", url, len(response.text))
    return response.text


async def fetch_to_cache(
    sfs_number: str, settings: Settings, client: httpx.AsyncClient | None = None
) -> Path:
    """Download a statute and write it to the cache directory.

    The response is checked before it is written, so that an error page served with
    status 200 never replaces a good copy.

    Riksdagen serves CRLF line endings. The text is stored with LF and written as
    bytes, because ``Path.write_text`` on Windows writes each CRLF as CR CR LF,
    which reads back as a blank line after every line.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form.
        settings: Settings holding base URL, timeout and cache directory.
        client: An HTTP client to use; a new one is created when None.

    Returns:
        Path of the written file.

    Raises:
        ValueError: If the response is not the consolidated text of this statute.
    """
    text = await fetch_statute(sfs_number, settings, client)
    header = patterns.SFS_NUMBER.search(text)
    if header is None or header.group(1) != sfs_number:
        raise ValueError(
            f"{document_url(sfs_number, settings)} is not the text of SFS {sfs_number}"
        )
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(sfs_number, settings.cache_dir)
    target.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    return target


async def cached_text(
    sfs_number: str, settings: Settings, client: httpx.AsyncClient | None = None
) -> str:
    """Return a statute's cached text, downloading it first if it is not cached.

    Args:
        sfs_number: SFS number in 'YYYY:NNN' form.
        settings: Settings holding base URL, timeout and cache directory.
        client: An HTTP client to use if a download is needed.

    Returns:
        The statute text with LF line endings.
    """
    target = cache_path(sfs_number, settings.cache_dir)
    if not target.exists():
        target = await fetch_to_cache(sfs_number, settings, client)
    return target.read_bytes().decode("utf-8")
