"""History sent with the button "Upload plant data with history"."""

from datetime import timedelta
import json
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from sqlalchemy.orm import Session

from custom_components.eta_webservices import button, upload
from custom_components.eta_webservices.const import DOMAIN, INSTANCE_UUID
from custom_components.eta_webservices.utils import plant_history
from homeassistant.components.recorder import Recorder, migration
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, recorder as recorder_helper
from homeassistant.util import dt as dt_util

HOURS = 24 * 40

# the recorder fixture inspects functions whose annotations name classes that
# these modules only import for type checking; Python 3.14 needs them to exist
for module, name, cls in (
    (migration, "Recorder", Recorder),
    (recorder_helper, "Session", Session),
):
    if not hasattr(module, name):
        setattr(module, name, cls)


def _uid(uri: str) -> str:
    return "eta_secret_" + uri.strip("/").replace("/", "_")


# the two parts of a Twin, a buffer, a heating circuit and the outside temperature
WOOD, PELLET = "/48/10391/0/0/12153", "/40/10401/0/0/12153"
KG, OUTSIDE = "/40/10401/0/0/12016", "/120/10241/0/0/12197"
BUFFER, ROOM = "/120/10251/0/0/12242", "/120/10101/0/11125/0"
STATUS, METER = "/40/10401/0/0/12000", "/48/10391/14877/0/2273"
UNSELECTED = "/40/10401/0/0/12018"
UNITS = {WOOD: "s", PELLET: "s", KG: "kg", OUTSIDE: "°C", BUFFER: "°C", ROOM: "°C"}


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """A Twin; the address and the entity ids hold a name that must not leave."""
    info = {
        _uid(uri): {"url": uri, "friendly_name": f"Name {uri}"}
        for uri in (*UNITS, METER, UNSELECTED)
    }
    result = MockConfigEntry(
        domain=DOMAIN,
        data={
            "host": "192.168.0.25",
            "stable_id": "secret",
            "FLOAT_DICT": info,
            "TEXT_DICT": {_uid(STATUS): {"url": STATUS, "friendly_name": "Status"}},
        },
    )
    result.add_to_hass(hass)
    return result


def _register(hass, entry, uri: str, **kwargs) -> str:
    return (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            DOMAIN,
            _uid(uri),
            config_entry=entry,
            suggested_object_id="secret_" + uri.replace("/", "_"),
            **kwargs,
        )
        .entity_id
    )


def _import(hass, entity_id: str, unit: str, value, gap: tuple[int, ...] = ()) -> None:
    start = dt_util.start_of_local_day() - timedelta(hours=HOURS)
    rows = [
        StatisticData(
            start=dt_util.as_utc(start) + timedelta(hours=h),
            min=value(h) - 1,
            mean=value(h),
            max=value(h) + 1,
        )
        for h in range(HOURS)
        if h not in gap
    ]
    meta = StatisticMetaData(
        mean_type=StatisticMeanType.ARITHMETIC,
        has_sum=False,
        name=None,
        source="recorder",
        statistic_id=entity_id,
        unit_class=None,
        unit_of_measurement=unit,
    )
    async_import_statistics(hass, meta, rows)


async def test_history_of_a_twin(recorder_mock, hass, entry) -> None:
    """Both boiler parts are sent by uri, with everything the analytics needs."""
    for uri, unit in UNITS.items():
        entity_id = _register(hass, entry, uri)
        hass.states.async_set(entity_id, "7.5", {"unit_of_measurement": unit})
        _import(
            hass, entity_id, unit, lambda h: 10.0 * h, (5, 6) if uri == WOOD else ()
        )
    disabled = _register(hass, entry, METER, disabled_by=er.RegistryEntryDisabler.USER)
    assert disabled
    status = _register(hass, entry, STATUS)
    hass.states.async_set(status, "Bereit")
    hass.states.async_set(status, "Pellet Betrieb")
    await async_wait_recording_done(hass)

    history, summary = await plant_history.async_collect_history(hass, entry)

    series = {s["uri"]: s for s in history["series"]}
    assert set(series) == set(UNITS)
    for uri in (WOOD, PELLET):  # counters: the hourly maximum
        assert series[uri]["role"] == "fullload"
        assert series[uri]["unit"] == "s"
        assert series[uri]["now"] == "7.5"
        assert series[uri]["period"] == "hour"
        assert len(series[uri]["values"]["max"]) == HOURS
    assert series[WOOD]["values"]["max"][4:8] == [41, None, None, 71]
    assert series[PELLET]["values"]["max"][4:8] == [41, 51, 61, 71]
    assert series[OUTSIDE]["values"]["mean"][:3] == [0, 10, 20]
    assert series[BUFFER]["period"] == "hour"
    # everything else per day, with minimum and maximum
    assert series[ROOM]["period"] == "day"
    assert set(series[ROOM]["values"]) == {"min", "mean", "max"}
    assert len(series[ROOM]["values"]["mean"]) == 40
    # the analytics inputs come first
    assert history["series"][-1]["uri"] == ROOM

    assert [c[1] for c in history["states"][0]["changes"]] == [
        "Bereit",
        "Pellet Betrieb",
    ]
    assert {w["uri"]: w["reason"] for w in history["without"]} == {
        METER: "disabled",
        UNSELECTED: "not_selected",
    }
    assert summary["count"] == 6
    assert (summary["last"] - summary["first"]).days == 40
    assert summary["missing"] == [f"Name {METER}", f"Name {UNSELECTED}"]
    # neither the entity ids nor the address of the terminal
    text = json.dumps(history)
    assert "secret" not in text
    assert "192.168" not in text


async def test_large_history_keeps_the_analytics_inputs(
    recorder_mock, hass, entry, monkeypatch
) -> None:
    """Over the size limit the least useful values are left out and named."""
    for uri, unit in UNITS.items():
        _import(hass, _register(hass, entry, uri), unit, lambda h: h * 1.37)
    await async_wait_recording_done(hass)
    history, _ = await plant_history.async_collect_history(hass, entry)
    first = history["series"][0]
    size = len(plant_history.gzip.compress(json.dumps(first).encode(), 6))
    monkeypatch.setattr(plant_history, "MAX_BYTES", size * 5)

    history, _ = await plant_history.async_collect_history(hass, entry)

    sent = [s["uri"] for s in history["series"]]
    skipped = [w["uri"] for w in history["without"] if w["reason"] == "skipped"]
    assert skipped
    assert sent[0] == first["uri"]
    assert ROOM in skipped or BUFFER in skipped
    assert {*sent, *skipped} == set(UNITS)


async def test_without_recorder(hass, entry) -> None:
    """No recorder: nothing breaks, the missing inputs are named."""
    _register(hass, entry, PELLET)
    history, summary = await plant_history.async_collect_history(hass, entry)
    assert history["series"] == []
    assert summary["count"] == 0
    assert f"Name {PELLET}" in summary["missing"]


async def test_only_the_history_button_sends_the_history(hass, entry) -> None:
    """The old button sends what it always sent."""
    data = {INSTANCE_UUID: "u", "responses": {}}
    summary = {"count": 0, "first": None, "last": None, "missing": ["Meter"]}
    sent = AsyncMock(return_value={"upload_id": "U-1", "status": "stored"})
    collect = AsyncMock(return_value=({"version": 1}, summary))
    config = {"host": "h", "port": 8080, "stable_id": "x"}
    with (
        patch.object(upload, "async_get_raw_data", AsyncMock(return_value=data)),
        patch.object(upload, "async_upload_plant_file", sent),
        patch.object(upload, "async_collect_history", collect),
        patch.object(upload.persistent_notification, "async_create") as notify,
    ):
        for cls in (
            button.EtaUploadPlantDataButton,
            button.EtaUploadPlantHistoryButton,
        ):
            entity = cls(config, hass, entry)
            entity.hass = hass
            await entity.async_press()

    assert sent.await_args_list[0].args[2] == data
    assert sent.await_args_list[1].args[2] == {**data, "history": {"version": 1}}
    collect.assert_awaited_once()
    texts = [call.args[1] for call in notify.call_args_list]
    assert "history" not in texts[0].lower()
    assert "Without history: Meter" in texts[1]
    assert button.EtaUploadPlantDataButton(config, hass, entry).unique_id == (
        "eta_x_upload_plant_data_btn"
    )


async def test_second_press_while_reading_is_refused(hass, entry) -> None:
    """Reading the history takes a while, it must not start twice."""
    data = {INSTANCE_UUID: "u", "responses": {}}

    async def press_again(*_args):
        with pytest.raises(HomeAssistantError) as err:
            await upload.async_upload_entry(hass, entry, with_history=True)
        assert err.value.translation_key == "upload_running"
        raise HomeAssistantError("stop")

    with (
        patch.object(upload, "async_get_raw_data", AsyncMock(return_value=data)),
        patch.object(upload, "async_collect_history", press_again),
        pytest.raises(HomeAssistantError, match="stop"),
    ):
        await upload.async_upload_entry(hass, entry, with_history=True)
    assert hass.data[upload._RUNNING_KEY] == set()
