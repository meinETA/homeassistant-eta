"""Read a few known values once, fresh from the terminal, for diagnostics.

    eta_webservices/entity_values/read {entry_id, uris: [uri, ...]}
        -> {entry_id, results: [
               {uri, value, unit, fetched_at}
             | {uri, error, message}
           ]}

Only URIs of the stored menu tree (menu_tree.py) of the entry can be read, so
neither the entity selection nor a free path decides what is requested: every
request is a GET of /user/var/{uri} on the entry's terminal. The values are
parsed like the values of the entities, with the same client, request timeout
and request limit (the semaphore shared with the coordinators).

Nothing is stored or changed: no values in the menu-tree store, no entities,
no options. A value that cannot be read is reported as an error, never as an
older stored value.

Errors per URI:
    unknown_uri       not a value of the stored menu tree of the entry
    timeout           not read by READ_DEADLINE, or the request timed out
    invalid_response  the terminal answered, but not with a value
    request_failed    the terminal could not be reached or refused
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
import logging
import re
from typing import Any
from xml.parsers.expat import ExpatError

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..api import EtaAPI, ValueRequest, read_batch  # noqa: TID252
from ..const import (  # noqa: TID252
    DEFAULT_MAX_PARALLEL_REQUESTS,
    MAX_PARALLEL_REQUESTS,
    REQUEST_SEMAPHORE,
)
from .values import display_value, value_request_list

_LOGGER = logging.getLogger(__name__)

# most URIs one command may read
MAX_READ_URIS = 20
# seconds until the values not read yet are given up
READ_DEADLINE = 30

ERR_UNKNOWN_URI = "unknown_uri"
ERR_TIMEOUT = "timeout"
ERR_INVALID_RESPONSE = "invalid_response"
ERR_REQUEST_FAILED = "request_failed"

# URIs of the menu are numeric paths like /120/10101/0/0/12197
_URI_PATTERN = re.compile(r"(?:/\d{1,6}){1,8}")


def _error(uri: str, code: str, message: str) -> dict[str, Any]:
    return {"uri": uri, "error": code, "message": message}


def _failure(uri: str, err: BaseException) -> dict[str, Any]:
    if isinstance(err, TimeoutError):
        return _error(uri, ERR_TIMEOUT, "The request timed out")
    if isinstance(err, (KeyError, TypeError, ValueError, ExpatError)):
        return _error(uri, ERR_INVALID_RESPONSE, "The terminal returned no value")
    return _error(uri, ERR_REQUEST_FAILED, f"Request failed ({type(err).__name__})")


async def async_read_values_once(
    hass: HomeAssistant,
    config: Mapping[str, Any],
    known_uris: set[str],
    uris: Iterable[str],
) -> list[dict[str, Any]]:
    """Read the given URIs now; return one result per URI, in their order.

    :param config: Runtime config of the loaded entry (host, port, semaphore, endpoint dicts)
    :param known_uris: URIs of the stored menu tree; only these are requested
    :param uris: URIs to read; duplicates are read once
    """
    uris = list(dict.fromkeys(uris))
    # endpoints of the entry keep the parsing of their entity
    handling = value_request_list(config)
    requests = {
        uri: ValueRequest(uri, **handling.get(uri, {}))
        for uri in uris
        if uri in known_uris and _URI_PATTERN.fullmatch(uri)
    }

    eta_client = EtaAPI(
        async_get_clientsession(hass),
        config[CONF_HOST],
        config[CONF_PORT],
        max_concurrent_requests=config.get(
            MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS
        ),
        # shared with the coordinators: no more parallel requests than usual
        request_semaphore=config.get(REQUEST_SEMAPHORE),
        read_only=True,
    )

    async def read(request: ValueRequest) -> dict[str, Any]:
        value, unit = await eta_client.get_data(
            request.uri,
            force_number_handling=request.force_number_handling,
            force_string_handling=request.force_string_handling,
        )
        return {
            "value": display_value(value),
            "unit": unit or None,
            "fetched_at": dt_util.utcnow().isoformat(),
        }

    deadline = asyncio.get_running_loop().time() + READ_DEADLINE
    batch = await read_batch(requests, read, deadline)

    results: list[dict[str, Any]] = []
    for uri in uris:
        if uri not in requests:
            results.append(
                _error(uri, ERR_UNKNOWN_URI, "Not a value of the plant's menu")
            )
        elif uri in batch.values:
            results.append({"uri": uri, **batch.values[uri]})
        elif uri in batch.failed:
            _LOGGER.debug("Reading %s failed: %r", uri, batch.failed[uri])
            results.append(_failure(uri, batch.failed[uri]))
        else:
            results.append(
                _error(uri, ERR_TIMEOUT, f"Not read within {READ_DEADLINE} s")
            )
    return results
