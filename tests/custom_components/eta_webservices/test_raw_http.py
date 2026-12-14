"""Tests for varinfo answers with an invalid HTTP status line (_api/raw_http.py).

Some terminals answer the varinfo requests with "HTTP/1.1 0 Unknown" but a
valid body, which aiohttp rejects. A fake terminal on 127.0.0.1 sends such
answers, so the real aiohttp parser is used.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Self

from aiohttp import ClientResponseError, ClientSession
import pytest
import xmltodict

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices._api.raw_http import (
    EtaInvalidHttpResponseError,
    IgnoredStatusResponse,
    get_text_ignoring_status,
    is_bad_status_line,
    mark_status_ignored,
)
from custom_components.eta_webservices.api import (
    STATUS_IGNORED_MARKER,
    EtaAPI,
    is_failed_raw_response,
    is_status_ignored_response,
)

# the fake terminal listens on 127.0.0.1
pytestmark = pytest.mark.usefixtures("socket_enabled")

VARINFO_URI = "/120/10251/12235/0/1106"
VARINFO_PATH = f"/user/varinfo/{VARINFO_URI}"
# varinfo answer of the terminal which sends the invalid status line
VARINFO_XML = (
    Path(__file__).parents[2] / "fixtures" / "varinfo_timeslot.xml"
).read_text(encoding="utf-8")

API_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
    '<api version="1.2" uri="/user/api"/></eta>'
)
MENU_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1"><menu uri="/user/menu">'
    '<fub uri="/120/10251" name="Warmwasserspeicher">'
    f'<object uri="{VARINFO_URI}" name="Zeitfenster 1"/>'
    "</fub></menu></eta>"
)
VAR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
    f'<value advTextOffset="0" unit="°C" uri="/user/var/{VARINFO_URI}" '
    'strValue="00:00 - 24:00 55" scaleFactor="10" decPlaces="0">0</value></eta>'
)
ERROR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
    "<error>Illegal resource identifier</error></eta>"
)
BAD_STATUS_LINE = "HTTP/1.1 0 Unknown"
# the raw data copies of the answers above, read ignoring the status line
MARKED_VARINFO_XML = mark_status_ignored(VARINFO_XML, BAD_STATUS_LINE)
MARKED_ERROR_XML = mark_status_ignored(ERROR_XML, BAD_STATUS_LINE)


def http_response(
    body: str,
    status_line: str = "HTTP/1.1 200 OK",
    content_type: str = "text/xml; charset=utf-8",
) -> bytes:
    """Return a response with a Content-Length."""
    data = body.encode("utf-8")
    return (
        f"{status_line}\r\nContent-Type: {content_type}\r\n"
        f"Content-Length: {len(data)}\r\n\r\n"
    ).encode("latin-1") + data


def bad_status(body: str) -> bytes:
    """Return a response with the invalid status line of the terminal."""
    return http_response(body, "HTTP/1.1 0 Unknown")


def chunked_response(body: str, status_line: str = "HTTP/1.1 0 Unknown") -> bytes:
    """Return a response with Transfer-Encoding: chunked (two chunks)."""
    data = body.encode("utf-8")
    half = len(data) // 2
    chunks = b"".join(
        f"{len(part):x}\r\n".encode() + part + b"\r\n"
        for part in (data[:half], data[half:])
    )
    return (
        (
            f"{status_line}\r\nContent-Type: text/xml\r\n"
            "Transfer-Encoding: chunked\r\n\r\n"
        ).encode("latin-1")
        + chunks
        + b"0\r\n\r\n"
    )


def eof_response(body: str) -> bytes:
    """Return a response without length, ended by closing the connection."""
    return b"HTTP/1.1 0 Unknown\r\nContent-Type: text/xml\r\n\r\n" + body.encode()


class FakeTerminal:
    """TCP server which answers every request with the bytes of a callback."""

    def __init__(self, respond: Callable[[str], bytes]) -> None:
        """Answer a request for a path with respond(path)."""
        self.respond = respond
        self.requests: Counter[str] = Counter()
        self.port = 0
        self._server: asyncio.Server | None = None

    async def __aenter__(self) -> Self:
        """Start the server on a free port of 127.0.0.1."""
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *exc_info) -> None:
        """Stop the server."""
        assert self._server is not None
        self._server.close()
        await self._server.wait_closed()

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            path = head.split(b" ", 2)[1].decode()
            self.requests[path] += 1
            writer.write(self.respond(path))
            await writer.drain()
        finally:
            writer.close()


def terminal_answers(path: str) -> bytes:
    """Answer like the terminal of the issue: varinfo with an invalid status line."""
    if path.startswith("/user/varinfo/"):
        if path == VARINFO_PATH:
            return bad_status(VARINFO_XML)
        return bad_status(ERROR_XML)
    if path == "/user/menu":
        return http_response(MENU_XML)
    if path == "/user/api":
        return http_response(API_XML)
    if path == f"/user/var/{VARINFO_URI}":
        return http_response(VAR_XML)
    return http_response(ERROR_XML)


# ---------------------------------------------------------------------------
# get_text_ignoring_status / is_bad_status_line
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("response", "status_line"),
    [
        (bad_status(VARINFO_XML), BAD_STATUS_LINE),
        (chunked_response(VARINFO_XML), BAD_STATUS_LINE),
        (eof_response(VARINFO_XML), BAD_STATUS_LINE),
        (
            http_response(VARINFO_XML, "HTTP/1.1 200 OK", "text/xml"),
            "HTTP/1.1 200 OK",
        ),
    ],
    ids=["content-length", "chunked", "until-eof", "valid-status"],
)
async def test_get_text_ignoring_status_reads_body(response: bytes, status_line: str):
    """The body is read with every framing, whatever the status line says."""
    async with FakeTerminal(lambda path: response) as terminal:
        result = await get_text_ignoring_status(
            "127.0.0.1", terminal.port, VARINFO_PATH
        )
    assert result == IgnoredStatusResponse(status_line, VARINFO_XML)
    assert "°C" in result.text
    assert terminal.requests == {VARINFO_PATH: 1}


async def test_get_text_ignoring_status_uses_the_charset():
    """The charset of the Content-Type header is used to decode the body."""
    body = "<eta>°C</eta>"
    response = (
        b"HTTP/1.1 0 Unknown\r\nContent-Type: text/xml; charset=ISO-8859-1\r\n"
        b"Content-Length: %d\r\n\r\n" % len(body.encode("latin-1"))
    ) + body.encode("latin-1")
    async with FakeTerminal(lambda path: response) as terminal:
        result = await get_text_ignoring_status(
            "127.0.0.1", terminal.port, VARINFO_PATH
        )
    assert result.text == body


@pytest.mark.parametrize(
    "response",
    [
        b"garbage\r\n\r\n<eta/>",
        b"HTTP/1.1 0 Unknown\r\nno header\r\n\r\n<eta/>",
        b"HTTP/1.1 0 Unknown\r\nContent-Length: many\r\n\r\n<eta/>",
        b"HTTP/1.1 0 Unknown\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n",
    ],
    ids=["status-line", "header", "content-length", "chunk-size"],
)
async def test_get_text_ignoring_status_rejects_invalid_responses(response: bytes):
    """A response which is not HTTP raises EtaInvalidHttpResponseError."""
    async with FakeTerminal(lambda path: response) as terminal:
        with pytest.raises(EtaInvalidHttpResponseError):
            await get_text_ignoring_status("127.0.0.1", terminal.port, VARINFO_PATH)


@pytest.mark.parametrize(
    "response",
    [
        b"",
        b"HTTP/1.1 0 Unknown\r\nContent-Length: 100\r\n\r\n<eta/>",
    ],
    ids=["no-answer", "short-body"],
)
async def test_get_text_ignoring_status_incomplete_response(response: bytes):
    """A connection closed too early raises ConnectionError (retried as transient)."""
    async with FakeTerminal(lambda path: response) as terminal:
        with pytest.raises(ConnectionError):
            await get_text_ignoring_status("127.0.0.1", terminal.port, VARINFO_PATH)


async def test_is_bad_status_line():
    """The error of aiohttp for an invalid status line is recognized."""
    async with (
        FakeTerminal(terminal_answers) as terminal,
        ClientSession() as session,
    ):
        with pytest.raises(ClientResponseError) as err_info:
            await session.get(f"http://127.0.0.1:{terminal.port}{VARINFO_PATH}")
    assert is_bad_status_line(err_info.value)

    other = ClientResponseError(None, (), status=500, message="Internal Server Error")
    assert not is_bad_status_line(other)
    assert not is_bad_status_line(OSError("Bad status line"))


def test_mark_status_ignored():
    """The marker is an XML comment at the end, which parsers ignore."""
    marked = mark_status_ignored(VARINFO_XML, BAD_STATUS_LINE)
    assert marked.startswith(VARINFO_XML)
    assert marked.endswith(f"{STATUS_IGNORED_MARKER}HTTP/1.1 0 Unknown -->\n")
    assert is_status_ignored_response(marked)
    assert not is_status_ignored_response(VARINFO_XML)
    assert xmltodict.parse(marked) == xmltodict.parse(VARINFO_XML)


@pytest.mark.parametrize(
    ("text", "status_line", "expected"),
    [
        ("<eta/>", "HTTP/1.1 0 Unknown", "<eta/>\n{m}HTTP/1.1 0 Unknown -->\n"),
        ("<eta/>\n", "HTTP/1.1 0 Unknown", "<eta/>\n{m}HTTP/1.1 0 Unknown -->\n"),
        ("<eta/>", "HTTP/1.1 0 --x---", "<eta/>\n{m}HTTP/1.1 0 -x -->\n"),
        ("<eta/>", "HTTP/1.1 0 \x00\x1b", "<eta/>\n{m}HTTP/1.1 0 ?? -->\n"),
        ("", "HTTP/1.1 0", "{m}HTTP/1.1 0 -->\n"),
    ],
    ids=["plain", "trailing-newline", "dashes", "control-chars", "empty-body"],
)
def test_mark_status_ignored_keeps_the_comment_valid(text, status_line, expected):
    """The status line is made safe for an XML comment."""
    assert mark_status_ignored(text, status_line) == expected.format(
        m=STATUS_IGNORED_MARKER
    )


def test_mark_status_ignored_limits_the_status_line():
    """A very long status line is cut."""
    marked = mark_status_ignored("<eta/>", "HTTP/1.1 0 " + "x" * 1000)
    assert len(marked) < len(STATUS_IGNORED_MARKER) + 250
    assert xmltodict.parse(marked) == {"eta": None}


# ---------------------------------------------------------------------------
# APIClient.get_text
# ---------------------------------------------------------------------------


async def test_get_text_falls_back_for_varinfo(caplog: pytest.LogCaptureFixture):
    """A varinfo request with an invalid status line is read ignoring it.

    The first call sends two requests (aiohttp, then the plain connection);
    after it, the varinfo requests skip aiohttp and send one request each.
    """
    other_path = "/user/varinfo//120/10251/0/0/1"
    async with (
        FakeTerminal(terminal_answers) as terminal,
        ClientSession() as session,
    ):
        client = APIClient(session, "127.0.0.1", terminal.port)
        client.raw_responses = {}

        assert await client.get_text(VARINFO_PATH) == VARINFO_XML
        assert client.varinfo_ignore_status
        assert client.raw_responses == {VARINFO_PATH: MARKED_VARINFO_XML}
        assert await client.get_text(other_path) == ERROR_XML
        assert await client.get_text(VARINFO_PATH) == VARINFO_XML

    assert terminal.requests == {VARINFO_PATH: 3, other_path: 1}
    # the returned texts are unchanged, the recorded copies have the marker
    assert client.raw_responses == {
        VARINFO_PATH: MARKED_VARINFO_XML,
        other_path: MARKED_ERROR_XML,
    }
    warnings = [r for r in caplog.records if "invalid HTTP status line" in r.message]
    assert len(warnings) == 1


async def test_get_text_falls_back_once_for_concurrent_requests(
    caplog: pytest.LogCaptureFixture,
):
    """Concurrent varinfo requests which all fail log the warning only once."""
    paths = [f"/user/varinfo//120/10251/0/0/{index}" for index in range(10)]
    async with (
        FakeTerminal(terminal_answers) as terminal,
        ClientSession() as session,
    ):
        client = APIClient(session, "127.0.0.1", terminal.port)
        texts = await asyncio.gather(*(client.get_text(path) for path in paths))
    assert texts == [ERROR_XML] * len(paths)
    warnings = [r for r in caplog.records if "invalid HTTP status line" in r.message]
    assert len(warnings) == 1


async def test_get_text_records_valid_responses_without_marker():
    """Responses read with aiohttp are recorded unchanged."""
    async with (
        FakeTerminal(terminal_answers) as terminal,
        ClientSession() as session,
    ):
        client = APIClient(session, "127.0.0.1", terminal.port)
        client.raw_responses = {}
        await client.get_text("/user/menu")
        await client.get_text(f"/user/var/{VARINFO_URI}")
    assert client.raw_responses == {
        "/user/menu": MENU_XML,
        f"/user/var/{VARINFO_URI}": VAR_XML,
    }


async def test_get_text_does_not_fall_back_for_other_paths():
    """Only varinfo requests are read ignoring the status line."""

    def respond(path: str) -> bytes:
        return bad_status(VAR_XML)

    async with (
        FakeTerminal(respond) as terminal,
        ClientSession() as session,
    ):
        client = APIClient(session, "127.0.0.1", terminal.port)
        with pytest.raises(ClientResponseError):
            await client.get_text(f"/user/var/{VARINFO_URI}")
        assert not client.varinfo_ignore_status


async def test_get_text_failed_fallback_does_not_set_the_flag():
    """If the second read fails as well, its error is raised and the flag stays off."""
    answers = iter([bad_status(VARINFO_XML), b"garbage\r\n\r\n"])
    async with (
        FakeTerminal(lambda path: next(answers)) as terminal,
        ClientSession() as session,
    ):
        client = APIClient(session, "127.0.0.1", terminal.port)
        with pytest.raises(EtaInvalidHttpResponseError):
            await client.get_text(VARINFO_PATH)
        assert not client.varinfo_ignore_status


# ---------------------------------------------------------------------------
# discovery and raw data collection
# ---------------------------------------------------------------------------


async def test_discovery_reads_varinfo_with_invalid_status_line():
    """The v1.2 discovery finds the endpoint and the raw data hold its varinfo."""
    async with (
        FakeTerminal(terminal_answers) as terminal,
        ClientSession() as session,
    ):
        api = EtaAPI(session, "127.0.0.1", terminal.port)
        dicts: list[dict] = [{}, {}, {}, {}, {}]
        raw: dict[str, str] = {}
        unread: dict[str, BaseException] = {}
        is_new_api = await api.get_all_sensors(
            False, *dicts, raw_responses=raw, unread_endpoints=unread
        )
        responses = await api.get_all_raw_responses(known=raw)

        # a new EtaAPI, like the raw data collection after a restart
        fresh = EtaAPI(session, "127.0.0.1", terminal.port)
        fresh_responses = await fresh.get_all_raw_responses()

    assert is_new_api is True
    assert not api.varinfo_fallback
    assert not unread
    found = {
        endpoint["url"]
        for endpoint_dict in dicts
        for endpoint in endpoint_dict.values()
    }
    assert VARINFO_URI in found
    for collected in (responses, fresh_responses):
        assert collected[VARINFO_PATH] == MARKED_VARINFO_XML
        assert not any(is_failed_raw_response(text) for text in collected.values())
        # every varinfo response has the marker, the other responses have not
        marked = {
            path for path, text in collected.items() if is_status_ignored_response(text)
        }
        assert marked == {
            path for path in collected if path.startswith("/user/varinfo/")
        }
