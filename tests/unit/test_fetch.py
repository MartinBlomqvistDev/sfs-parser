# Unit tests for fetching statute text and for the settings that steer it. The
# HTTP layer runs against httpx's mock transport, so no test touches the network.

import asyncio
from functools import partial
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from sfs_parser.fetch import (
    cache_path,
    cached_text,
    document_url,
    fetch_statute,
    fetch_to_cache,
)
from sfs_parser.settings import Settings, load_settings

# The smallest text that is recognised as skollagen.
SKOLLAGEN = "Skollag (2010:800)\n\nSFS nr: 2010:800\n"


def make_settings(cache_dir: Path) -> Settings:
    """Build settings pointing at a test cache directory.

    Args:
        cache_dir: Where fetched text should be written.

    Returns:
        Settings with riksdagen's base URL and a short timeout.
    """
    return Settings.model_validate(
        {
            "base_url": "https://data.riksdagen.se/dokument",
            "timeout_seconds": 5.0,
            "cache_dir": cache_dir,
        }
    )


def respond(body: str, status: int, request: httpx.Request) -> httpx.Response:
    """Answer any request with a fixed body and status.

    Args:
        body: Response text.
        status: Response status code.
        request: The incoming request, which is ignored.

    Returns:
        The canned response.
    """
    return httpx.Response(status, text=body)


def serve(body: str, status: int = 200) -> httpx.AsyncClient:
    """Return a client whose every request is answered with ``body``.

    Args:
        body: Response text.
        status: Response status code.

    Returns:
        An async client backed by a mock transport.
    """
    transport = httpx.MockTransport(partial(respond, body, status))
    return httpx.AsyncClient(transport=transport)


class TestUrls:
    """Where a statute is fetched from and cached to."""

    def test_document_url_uses_the_dash_form_of_the_number(self, tmp_path: Path) -> None:
        """'2010:800' becomes 'sfs-2010-800.text'."""
        url = document_url("2010:800", make_settings(tmp_path))
        assert url == "https://data.riksdagen.se/dokument/sfs-2010-800.text"

    def test_cache_path_uses_the_same_file_name(self, tmp_path: Path) -> None:
        """The cached file is named like the document."""
        assert cache_path("2010:800", tmp_path) == tmp_path / "sfs-2010-800.text"


class TestFetch:
    """Downloading and caching."""

    def test_fetch_returns_the_document_text(self, tmp_path: Path) -> None:
        """The response body is returned as it was served."""
        text = asyncio.run(fetch_statute("2010:800", make_settings(tmp_path), serve("Skollag")))
        assert text == "Skollag"

    def test_fetch_fails_loudly_on_an_error_status(self, tmp_path: Path) -> None:
        """A 404 raises instead of returning an error page as statute text."""
        with pytest.raises(httpx.HTTPStatusError):
            asyncio.run(fetch_statute("2010:800", make_settings(tmp_path), serve("", 404)))

    def test_fetch_to_cache_writes_the_file(self, tmp_path: Path) -> None:
        """The cache directory is created and the text written into it."""
        settings = make_settings(tmp_path / "cache")
        path = asyncio.run(fetch_to_cache("2010:800", settings, serve(SKOLLAGEN)))
        assert path == tmp_path / "cache" / "sfs-2010-800.text"
        assert path.read_text(encoding="utf-8") == SKOLLAGEN

    def test_fetch_to_cache_stores_lf_line_endings(self, tmp_path: Path) -> None:
        """CRLF as served is stored as LF, byte for byte, on every platform."""
        settings = make_settings(tmp_path)
        path = asyncio.run(
            fetch_to_cache("2010:800", settings, serve(SKOLLAGEN.replace("\n", "\r\n")))
        )
        assert path.read_bytes() == SKOLLAGEN.encode()

    @pytest.mark.parametrize(
        "body", ["<html>Tjänsten är inte tillgänglig</html>", "Lag\n\nSFS nr: 2017:900\n"]
    )
    def test_a_response_that_is_not_the_statute_leaves_the_cache_alone(
        self, tmp_path: Path, body: str
    ) -> None:
        """An error page or another statute never replaces a good copy."""
        cached = tmp_path / "sfs-2010-800.text"
        cached.write_text(SKOLLAGEN, encoding="utf-8")
        with pytest.raises(ValueError, match="is not the text of SFS 2010:800"):
            asyncio.run(fetch_to_cache("2010:800", make_settings(tmp_path), serve(body)))
        assert cached.read_text(encoding="utf-8") == SKOLLAGEN


class TestCachedText:
    """Reading a statute from the cache, downloading only when it is missing."""

    def test_a_cached_statute_is_read_without_a_request(self, tmp_path: Path) -> None:
        """A cached file is returned as is; the failing client is never called."""
        settings = make_settings(tmp_path)
        settings.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path("2010:800", settings.cache_dir).write_bytes(b"Cachad")
        text = asyncio.run(cached_text("2010:800", settings, serve("", status=500)))
        assert text == "Cachad"

    def test_a_missing_statute_is_downloaded_and_cached(self, tmp_path: Path) -> None:
        """Without a cached file the text is fetched, stored and returned."""
        settings = make_settings(tmp_path)
        text = asyncio.run(cached_text("2010:800", settings, serve(SKOLLAGEN)))
        assert text == SKOLLAGEN
        assert cache_path("2010:800", settings.cache_dir).exists()


class TestSettings:
    """Settings read from YAML."""

    def test_packaged_defaults_point_at_riksdagen(self) -> None:
        """The shipped settings file loads and names riksdagen's API."""
        settings = load_settings()
        assert str(settings.base_url).startswith("https://data.riksdagen.se/")

    def test_an_unknown_field_fails_loudly(self, tmp_path: Path) -> None:
        """A misspelt key is an error, not a silently ignored setting."""
        path = tmp_path / "settings.yaml"
        path.write_text(
            "base_url: https://example.org\ntimeout_seconds: 1\ncache_dir: x\ntimeuot: 2\n",
            encoding="utf-8",
        )
        with pytest.raises(ValidationError):
            load_settings(path)
