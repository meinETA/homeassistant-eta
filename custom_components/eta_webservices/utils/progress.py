"""Time based progress reports of the (re)discovery.

The discovery calls its progress callback in small steps (about every 2 to
5 %), which would be too often for a notification or a websocket event, so the
reports are passed on at most every PROGRESS_INTERVAL seconds.
"""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

# seconds between two progress reports
PROGRESS_INTERVAL = 5.0


class ProgressThrottle:
    """Pass the progress on in whole percent, at most every PROGRESS_INTERVAL.

    The caller reports 0 % itself when it starts, so the first update waits for
    the interval as well. An update that comes too early is held back and sent
    once the interval has passed (the newest one, if more follow meanwhile), so
    a slow phase still shows its last progress. Call close() at the end: it
    drops a held back update, the final state follows anyway.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        report: Callable[[int], None],
        interval: float | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Start the interval: the caller has just reported 0 %."""
        self._hass = hass
        self._report = report
        self._interval = PROGRESS_INTERVAL if interval is None else interval
        self._clock = clock or hass.loop.time
        self._last_report = self._clock()
        self._latest = 0
        self._unsub_timer: CALLBACK_TYPE | None = None

    @callback
    def update(self, progress: float | None) -> None:
        """Take a progress value between 0 and 1 (None: no progress known)."""
        if progress is None:
            return
        # round first: 0.58 * 100 is 57.99... in floating point
        percent = max(0, min(int(round(progress * 100, 6)), 100))
        if percent <= self._latest:
            return
        self._latest = percent
        if self._unsub_timer is not None:
            # the timer sends the newest value
            return
        wait = self._last_report + self._interval - self._clock()
        if wait <= 0:
            self._send()
        else:
            self._unsub_timer = async_call_later(self._hass, wait, self._on_timer)

    @callback
    def close(self) -> None:
        """Drop a held back update."""
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None

    @callback
    def _on_timer(self, _now) -> None:
        self._unsub_timer = None
        self._send()

    @callback
    def _send(self) -> None:
        self._last_report = self._clock()
        self._report(self._latest)
