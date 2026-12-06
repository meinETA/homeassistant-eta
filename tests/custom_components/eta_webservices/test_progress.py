"""Tests for the time based progress reports (utils/progress.py)."""

from datetime import timedelta

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.eta_webservices.utils.progress import ProgressThrottle
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _throttle(hass: HomeAssistant, interval: float = 10.0):
    reports: list[int] = []
    clock = _Clock()
    throttle = ProgressThrottle(hass, reports.append, interval=interval, clock=clock)
    return throttle, reports, clock


def _fire(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))


async def test_reports_in_whole_percent_after_the_interval(hass: HomeAssistant):
    """Updates within the interval are held back, the newest follows after it."""
    throttle, reports, clock = _throttle(hass)

    throttle.update(0.051)
    throttle.update(0.123)
    assert reports == []

    clock.now += 10
    _fire(hass, 10)
    await hass.async_block_till_done()
    assert reports == [12]

    # nothing new: no report
    clock.now += 30
    _fire(hass, 40)
    await hass.async_block_till_done()
    assert reports == [12]

    # the interval has passed since the last report: at once
    throttle.update(0.5)
    assert reports == [12, 50]


async def test_ignores_none_and_going_back(hass: HomeAssistant):
    """Only a higher percentage counts; values are capped at 100."""
    throttle, reports, clock = _throttle(hass)
    clock.now += 10

    throttle.update(None)
    throttle.update(0.004)
    assert reports == []

    throttle.update(0.3)
    throttle.update(0.2)
    clock.now += 10
    throttle.update(0.3)
    throttle.update(1.5)
    assert reports == [30, 100]


async def test_close_drops_held_back_update(hass: HomeAssistant):
    """After close, a held back update is not sent."""
    throttle, reports, clock = _throttle(hass)

    throttle.update(0.4)
    throttle.close()
    clock.now += 10
    _fire(hass, 10)
    await hass.async_block_till_done()

    assert reports == []
    throttle.close()


async def test_interval_zero_reports_every_increase(hass: HomeAssistant):
    """Without an interval, every higher percentage goes out at once."""
    throttle, reports, _clock = _throttle(hass, interval=0)

    for progress in (0.05, 0.055, 0.1, 0.1, 0.58, 0.999):
        throttle.update(progress)

    assert reports == [5, 10, 58, 99]
