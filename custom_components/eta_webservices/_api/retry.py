"""Retry of requests which failed because the terminal could not be reached.

Used by the sensor discovery and the raw data collection. Both send all their
requests at once; the ones which failed are retried here one at a time, in up
to RETRY_ROUNDS rounds. Only transient errors (network errors and timeouts) are
retried: an error answer of the terminal is a valid answer and would not change.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping
import logging
from typing import TypeVar
from xml.sax.saxutils import quoteattr

from aiohttp import ClientError

from ..const import HTTP_REQUEST_TIMEOUT  # noqa: TID252

_LOGGER = logging.getLogger(__name__)

# The module values are read on every call, so tests can change them.
RETRY_ROUNDS = 3
# delay before a retry round in seconds, multiplied by the round number
RETRY_DELAY = 30.0
# timeout of every retried request, in seconds; the request itself times out
# after the same time, this also covers the wait for the request semaphore
RETRY_TIMEOUT = float(HTTP_REQUEST_TIMEOUT)
# a retry round is given up after this many failures in a row (terminal still unreachable)
RETRY_MAX_CONSECUTIVE_FAILURES = 10

TRANSIENT_ERRORS: tuple[type[BaseException], ...] = (ClientError, TimeoutError, OSError)

# Attribute of the <error> node of a placeholder for a failed request
FAILED_RAW_RESPONSE_ATTRIBUTE = "rawDataCollectionFailed"

_K = TypeVar("_K")
_T = TypeVar("_T")


def failed_raw_response(
    suffix: str, err: BaseException, source: str = "raw data collection"
) -> str:
    """Return the placeholder raw response of an endpoint which could not be read.

    It has the format of an error answer of the terminal, so everything which
    reads the raw responses (like the test fixtures) handles it like one. Only
    the type of the exception is stored: its message may contain the host.

    :param suffix: Path of the request, like /user/var//120/1/123
    :param err: Last error of the request
    :param source: What sent the request ("discovery" or "raw data collection")
    """
    error_type = type(err).__name__
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">\n'
        f" <error uri={quoteattr(suffix)} {FAILED_RAW_RESPONSE_ATTRIBUTE}={quoteattr(error_type)}>"
        f"Request failed during {source}: {error_type}</error>\n"
        "</eta>\n"
    )


def is_failed_raw_response(text: str) -> bool:
    """Return True if a raw response is a placeholder for a failed request."""
    return f" {FAILED_RAW_RESPONSE_ATTRIBUTE}=" in text


def is_transient_error(err: BaseException) -> bool:
    """Return True if a request failed because the terminal could not be reached."""
    return isinstance(err, TRANSIENT_ERRORS)


def summarize_errors(errors: Mapping[object, BaseException]) -> str:
    """Return the number of errors by type, like "TimeoutError: 3, ClientError: 1"."""
    counts = Counter(type(err).__name__ for err in errors.values())
    return ", ".join(f"{name}: {count}" for name, count in counts.most_common())


async def retry_failed_requests(
    failed: dict[_K, BaseException],
    request: Callable[[_K], Awaitable[_T]],
    results: dict[_K, _T],
    description: str,
    progress_callback: Callable[[str, float | None], None] | None = None,
    rounds: int | None = None,
    delay: float | None = None,
) -> None:
    """Retry the requests which failed with a transient error.

    The requests run one at a time. A successful one moves from failed to
    results; a failed one keeps its newest error in failed. A request which
    fails with another error is not retried again. Failures which were not
    transient in the first place are left untouched.

    :param failed: Error of every failed request, by key (changed in place)
    :param request: Sends the request of a key again and returns its result
    :param results: Results by key, the successful retries are added
    :param description: What is requested, for the log
    :param progress_callback: Optional callback, gets a message for every round
    :param rounds: Number of retry rounds (default RETRY_ROUNDS)
    :param delay: Delay before the first round in seconds, multiplied by the
        round number for the later ones (default RETRY_DELAY)
    """
    rounds = RETRY_ROUNDS if rounds is None else rounds
    delay = RETRY_DELAY if delay is None else delay
    for retry_round in range(1, rounds + 1):
        pending = [key for key, err in failed.items() if is_transient_error(err)]
        if not pending:
            return
        wait = delay * retry_round
        _LOGGER.info(
            "%s: %d requests failed, retry round %d of %d in %.0f s",
            description,
            len(pending),
            retry_round,
            rounds,
            wait,
        )
        if progress_callback is not None:
            progress_callback(
                f"Retrying {len(pending)} failed requests (round {retry_round})", None
            )
        await asyncio.sleep(wait)

        consecutive_failures = 0
        for key in pending:
            try:
                async with asyncio.timeout(RETRY_TIMEOUT):
                    results[key] = await request(key)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("%s: retry failed for %s: %r", description, key, err)
                failed[key] = err
                if not is_transient_error(err):
                    # the terminal answered, but with an error
                    continue
                consecutive_failures += 1
                if consecutive_failures >= RETRY_MAX_CONSECUTIVE_FAILURES:
                    _LOGGER.info(
                        "%s: %d retries failed in a row, giving up retry round %d",
                        description,
                        consecutive_failures,
                        retry_round,
                    )
                    break
            else:
                del failed[key]
                consecutive_failures = 0
