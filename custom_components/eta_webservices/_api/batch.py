"""Read many values at once, giving up on the ones not read by a deadline.

The coordinators read all their values in one batch per round. Whatever is
read by the deadline is used; the requests still queued or running then are
cancelled, so one slow round cannot hold up the next one or discard what
was already read.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Hashable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Generic, NamedTuple, TypeVar

K = TypeVar("K", bound=Hashable)


class _Unfinished:
    """Result of a request that was cancelled at the deadline."""

    def __repr__(self) -> str:
        return "UNFINISHED"


UNFINISHED: Any = _Unfinished()

# called by the HTTP client once a request of a batch got its turn (the
# request semaphore); set per request task by read_batch
_request_started: ContextVar[Callable[[], None] | None] = ContextVar(
    "eta_request_started", default=None
)


def note_request_started() -> None:
    """Record that the current batch request is being sent to the terminal."""
    if (callback := _request_started.get()) is not None:
        callback()


class ValueRequest(NamedTuple):
    """One value to read from /user/var/{uri}.

    A switch request reads the raw state (like 1803) instead of the value.
    """

    uri: str
    force_number_handling: bool = False
    force_string_handling: bool = False
    switch: bool = False


@dataclass
class ValueBatch(Generic[K]):
    """The result of a batch read."""

    # value (or raw switch state) of every request that was read, by key
    values: dict[K, Any] = field(default_factory=dict)
    # requests that failed before the deadline, by key
    failed: dict[K, BaseException] = field(default_factory=dict)
    # number of requests in the batch
    requested: int = 0
    # requests not finished by the deadline: the ones still waiting for
    # their turn (the request semaphore) and the ones sent but not answered
    waiting: list[K] = field(default_factory=list)
    hung: list[K] = field(default_factory=list)

    @property
    def unfinished(self) -> int:
        """Return the number of requests not finished by the deadline."""
        return len(self.waiting) + len(self.hung)


class BatchOrder(Generic[K]):
    """The order of the requests of repeated batches.

    Requests still waiting for their turn at the last deadline go first, so
    the same requests are not always the ones cut off. Requests which were
    sent but not answered in time, or failed, go last until they are read
    again: a slow endpoint holds a request slot, so it must not delay the
    others.
    """

    def __init__(self) -> None:
        self.first: set[K] = set()
        self.last: set[K] = set()

    def sort(self, keys: Sequence[K]) -> list[K]:
        """Return the keys in the order to request them."""
        return sorted(keys, key=lambda key: (key in self.last, key not in self.first))

    def update(self, batch: ValueBatch[K]) -> None:
        """Remember the outcome of a batch for the next one."""
        self.first = set(batch.waiting)
        self.last = (self.last | set(batch.hung) | set(batch.failed)) - set(
            batch.values
        )


async def gather_until(
    factories: Sequence[Callable[[], Awaitable[Any]]], deadline: float | None
) -> list[Any]:
    """Run the awaitables concurrently until the deadline.

    The tasks are created in the order given, so with a shared semaphore the
    requests reach the terminal in that order.

    :param factories: Functions returning the awaitables to run
    :param deadline: Event loop time (loop.time()) to give up at, None to wait for all
    :return: Per awaitable its result, its exception, or UNFINISHED if it was cancelled at the deadline
    """
    if not factories:
        return []
    loop = asyncio.get_running_loop()
    tasks = [asyncio.ensure_future(factory()) for factory in factories]
    try:
        _, pending = await asyncio.wait(
            tasks,
            timeout=None if deadline is None else max(0.0, deadline - loop.time()),
        )
    except asyncio.CancelledError:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)

    results: list[Any] = []
    for task in tasks:
        if task in pending or task.cancelled():
            results.append(UNFINISHED)
        elif (err := task.exception()) is not None:
            results.append(err)
        else:
            results.append(task.result())
    return results


async def read_batch(
    requests: Mapping[K, ValueRequest],
    read: Callable[[ValueRequest], Awaitable[Any]],
    deadline: float | None = None,
    order: BatchOrder[K] | None = None,
) -> ValueBatch[K]:
    """Read the requested values until the deadline.

    :param requests: Values to read, by any key
    :param read: Reads one request
    :param deadline: Event loop time to give up at, None to wait for all
    :param order: Order of repeated batches; updated with the outcome of this one
    :return: The values read, the failed and the unfinished requests
    """
    keys = order.sort(list(requests)) if order is not None else list(requests)
    batch: ValueBatch[K] = ValueBatch(requested=len(keys))
    started: set[K] = set()

    async def read_one(key: K) -> Any:
        _request_started.set(lambda: started.add(key))
        return await read(requests[key])

    results = await gather_until(
        [lambda key=key: read_one(key) for key in keys], deadline
    )
    for key, result in zip(keys, results, strict=True):
        if result is UNFINISHED:
            (batch.hung if key in started else batch.waiting).append(key)
        elif isinstance(result, BaseException):
            batch.failed[key] = result
        else:
            batch.values[key] = result
    if order is not None:
        order.update(batch)
    return batch
