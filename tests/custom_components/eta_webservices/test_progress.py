"""Tests for the time based progress reports (utils/progress.py)."""

from datetime import timedelta

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.eta_webservices.const import BACKGROUND_DISCOVERY, DOMAIN
from custom_components.eta_webservices.plant_card.topology import async_get_topology
from custom_components.eta_webservices.utils.progress import ProgressThrottle
from homeassistant.const import CONF_HOST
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


async def test_topology_reports_running_discovery(hass: HomeAssistant):
    """While the first discovery runs, the card says so instead of "nothing detected"."""
    running = MockConfigEntry(
        domain=DOMAIN,
        title="A",
        data={CONF_HOST: "1.1.1.1", BACKGROUND_DISCOVERY: True},
    )
    done = MockConfigEntry(domain=DOMAIN, title="B", data={CONF_HOST: "2.2.2.2"})
    running.add_to_hass(hass)
    done.add_to_hass(hass)

    result = {entry["title"]: entry for entry in async_get_topology(hass)}

    assert result["A"]["discovering"] is True
    assert result["B"]["discovering"] is False
