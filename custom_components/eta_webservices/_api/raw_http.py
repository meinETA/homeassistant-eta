"""Plain HTTP GET which ignores the status line of the response.

Some terminals answer the varinfo requests with an invalid status line
("HTTP/1.1 0 Unknown") but a valid body. aiohttp rejects such a response
before reading the body, so these requests are read again here, over a plain
TCP connection: the status line is only checked to start with "HTTP/", the
body is read as usual.

The copy of such a response in the raw data gets a marker comment at its end
(mark_status_ignored), so the raw data show which responses had an invalid
status line, and which one.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import NamedTuple

from aiohttp import ClientResponseError
from aiohttp.http_exceptions import BadStatusLine

from ..const import HTTP_CONNECT_TIMEOUT, HTTP_REQUEST_TIMEOUT  # noqa: TID252

_LOGGER = logging.getLogger(__name__)

# limit of a header line, and of the size line of a chunk
_LINE_LIMIT = 64 * 1024
# start of the comment which marks a response read ignoring its status line
STATUS_IGNORED_MARKER = "<!-- eta_webservices: invalid status line ignored: "
# longest status line copied into the marker
_MARKER_STATUS_LINE_LIMIT = 200


class EtaInvalidHttpResponseError(ValueError):
    """The terminal sent a response which could not be read as HTTP."""


class IgnoredStatusResponse(NamedTuple):
    """Response read ignoring its status line."""

    status_line: str
    text: str


def mark_status_ignored(text: str, status_line: str) -> str:
    """Return a response text with the marker comment of an ignored status line.

    The comment is appended, as a comment before the XML declaration would be
    invalid XML; xmltodict ignores it. The status line is made safe for a
    comment (no "--", no control characters).
    """
    line = "".join(
        char if char.isprintable() else "?"
        for char in status_line[:_MARKER_STATUS_LINE_LIMIT]
    )
    while "--" in line:
        line = line.replace("--", "-")
    line = line.rstrip("-")
    separator = "" if not text or text.endswith("\n") else "\n"
    return f"{text}{separator}{STATUS_IGNORED_MARKER}{line} -->\n"


def is_status_ignored_response(text: str) -> bool:
    """Return True if a raw response was read ignoring an invalid status line."""
    return STATUS_IGNORED_MARKER in text


def is_bad_status_line(err: BaseException) -> bool:
    """Return True if aiohttp rejected a response because of its status line.

    aiohttp passes the error of its parser on as a plain HttpProcessingError
    (whose cause is the parser error), so the message is checked as well.
    """
    if not isinstance(err, ClientResponseError):
        return False
    cause: BaseException | None = err
    seen: set[int] = set()
    while cause is not None and id(cause) not in seen:
        if isinstance(cause, BadStatusLine):
            return True
        seen.add(id(cause))
        cause = cause.__cause__ or cause.__context__
    return str(err.message).startswith("Bad status line")


def _parse_head(head: bytes) -> tuple[str, dict[str, str]]:
    """Return the status line and the headers (lower case names) of a response head."""
    lines = head.decode("latin-1").split("\r\n")
    status_line = lines[0]
    if not status_line.startswith("HTTP/"):
        raise EtaInvalidHttpResponseError(f"Invalid status line {status_line!r}")
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if not line:
            continue
        name, sep, value = line.partition(":")
        if not sep:
            raise EtaInvalidHttpResponseError(f"Invalid header line {line!r}")
        headers[name.strip().lower()] = value.strip()
    return status_line, headers


async def _read_chunked(reader: asyncio.StreamReader) -> bytes:
    """Read a body with Transfer-Encoding: chunked."""
    body = bytearray()
    while True:
        size_line = await reader.readuntil(b"\r\n")
        size_text = size_line[:-2].split(b";", 1)[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError:
            raise EtaInvalidHttpResponseError(
                f"Invalid chunk size {size_text!r}"
            ) from None
        if size == 0:
            # skip the trailer up to the empty line; a missing one is ignored
            with contextlib.suppress(asyncio.IncompleteReadError):
                while await reader.readuntil(b"\r\n") != b"\r\n":
                    pass
            return bytes(body)
        body += await reader.readexactly(size)
        if await reader.readexactly(2) != b"\r\n":
            raise EtaInvalidHttpResponseError("Missing line break after a chunk")


async def _read_body(reader: asyncio.StreamReader, headers: dict[str, str]) -> bytes:
    """Read the body of a response, as announced by its headers."""
    if "chunked" in headers.get("transfer-encoding", "").lower():
        return await _read_chunked(reader)
    if (length := headers.get("content-length")) is not None:
        try:
            size = int(length)
        except ValueError:
            raise EtaInvalidHttpResponseError(
                f"Invalid Content-Length {length!r}"
            ) from None
        return await reader.readexactly(size)
    return await reader.read()


def _charset(headers: dict[str, str]) -> str:
    """Return the charset of the Content-Type header, utf-8 if there is none."""
    for part in headers.get("content-type", "").split(";")[1:]:
        name, _, value = part.partition("=")
        if name.strip().lower() == "charset" and value.strip():
            return value.strip().strip('"')
    return "utf-8"


async def get_text_ignoring_status(
    host: str, port: int, suffix: str
) -> IgnoredStatusResponse:
    """Send a GET request over a plain connection and return the response.

    The status code is ignored, the status line is returned with the text.
    Times out after HTTP_REQUEST_TIMEOUT seconds.

    :param suffix: Path of the request, like /user/varinfo//120/1/123
    :raises ConnectionError: If the connection closed before the response was complete
    :raises EtaInvalidHttpResponseError: If the response could not be read as HTTP
    """
    async with asyncio.timeout(HTTP_REQUEST_TIMEOUT):
        async with asyncio.timeout(HTTP_CONNECT_TIMEOUT):
            reader, writer = await asyncio.open_connection(
                host, port, limit=_LINE_LIMIT
            )
        try:
            writer.write(
                f"GET {suffix} HTTP/1.1\r\n"
                f"Host: {host}:{port}\r\n"
                "Accept: */*\r\n"
                "Accept-Encoding: identity\r\n"
                "Connection: close\r\n\r\n".encode("latin-1")
            )
            await writer.drain()
            try:
                head = await reader.readuntil(b"\r\n\r\n")
                status_line, headers = _parse_head(head[:-4])
                body = await _read_body(reader, headers)
            except asyncio.IncompleteReadError as err:
                raise ConnectionError(
                    f"Connection closed after {len(err.partial)} bytes of a partial read"
                ) from err
            except asyncio.LimitOverrunError as err:
                raise EtaInvalidHttpResponseError("Response line too long") from err
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
    _LOGGER.debug("Read %s ignoring the status line %r", suffix, status_line)
    try:
        text = body.decode(_charset(headers), errors="replace")
    except LookupError:
        text = body.decode("utf-8", errors="replace")
    return IgnoredStatusResponse(status_line, text)
