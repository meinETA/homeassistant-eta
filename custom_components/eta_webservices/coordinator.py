"""Coordinator for ETA sensor updates."""

from __future__ import annotations

from asyncio import Lock, get_running_loop, timeout_at
from collections.abc import Iterable, Mapping
from datetime import timedelta
import logging
import time
from typing import Any
from xml.parsers.expat import ExpatError

from aiohttp import ClientError

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ENDPOINT_TYPE_FORCED_NUMBER,
    BatchOrder,
    EtaAPI,
    ETAEndpoint,
    ETAError,
    ValueBatch,
    ValueRequest,
)
from .const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    COORDINATOR_WARNING_INTERVAL,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
    CUSTOM_UNITS,
    DEFAULT_FAST_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    FAST_UPDATE_INTERVAL,
    FAST_UPDATE_MAX,
    FLOAT_DICT,
    LAST_COORDINATOR_WARNING_TIMESTAMP,
    LAST_UNREAD_VALUES_WARNING_TIMESTAMP,
    MAX_MISSED_UPDATES,
    MAX_PARALLEL_REQUESTS,
    PAUSE_COORDINATORS_MAX_DURATION,
    PAUSE_COORDINATORS_START_TIMESTAMP,
    PENDING_DICT,
    READ_LOCK,
    REQUEST_SEMAPHORE,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from .plant_card.topology import async_fast_uris

_LOGGER = logging.getLogger(__name__)

_TIMESLOT_UNITS = (CUSTOM_UNIT_TIMESLOT, CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE)


def _read_lock(config: dict) -> Lock:
    """Return the lock that keeps the polls of one entry from overlapping."""
    return config.setdefault(READ_LOCK, Lock())


def _switch_states(
    states: Mapping[str, object], switch_queries: dict[str, tuple[str, int, int]]
) -> dict[str, bool]:
    """Turn raw switch values into on/off by the switch's on value."""
    data: dict[str, bool] = {}
    for uri, on_value, _ in switch_queries.values():
        result = states.get(uri)
        if result is None or isinstance(result, BaseException):
            continue
        data[uri] = int(result) == on_value
    return data


# kinds of values read in one batch, see _requests()
_VALUE = "value"
_SWITCH = "switch"
_WRITABLE = "writable"


def _requests(
    sensors: Mapping[str, Mapping[str, bool]],
    switch_uris: Iterable[str] = (),
    writables: Iterable[str] = (),
) -> dict[tuple[str, str], ValueRequest]:
    """Build the requests of one batch, keyed by (kind, uri)."""
    requests: dict[tuple[str, str], ValueRequest] = {
        (_VALUE, uri): ValueRequest(
            uri,
            force_string_handling=flags.get("force_string_handling", False),
            force_number_handling=flags.get("force_number_handling", False),
        )
        for uri, flags in sensors.items()
    }
    requests.update(
        {(_SWITCH, uri): ValueRequest(uri, switch=True) for uri in switch_uris}
    )
    requests.update({(_WRITABLE, uri): ValueRequest(uri) for uri in writables})
    return requests


def _values_of(batch: ValueBatch[tuple[str, str]], kind: str) -> dict[str, object]:
    """Return the values of one kind of a batch, by uri."""
    return {uri: value for (k, uri), value in batch.values.items() if k == kind}


def _paused(config: dict) -> bool:
    """Return whether the coordinators are paused for an endpoint (re)discovery."""
    pause_start_timestamp = config.get(PAUSE_COORDINATORS_START_TIMESTAMP)
    return (
        pause_start_timestamp is not None
        and time.time() - pause_start_timestamp < PAUSE_COORDINATORS_MAX_DURATION
    )


def _deadline(coordinator: DataUpdateCoordinator) -> float | None:
    """Return the deadline of a round: one update interval from now."""
    if coordinator.update_interval is None:
        return None
    return get_running_loop().time() + coordinator.update_interval.total_seconds()


def _warn_unread(
    config: dict, name: str, batch: ValueBatch, coordinator: DataUpdateCoordinator
) -> None:
    """Warn (at most every COORDINATOR_WARNING_INTERVAL) about values not read in time."""
    if not batch.unfinished or coordinator.update_interval is None:
        return
    seconds = coordinator.update_interval.total_seconds()
    if (
        time.time() - config.get(LAST_UNREAD_VALUES_WARNING_TIMESTAMP, 0)
        <= COORDINATOR_WARNING_INTERVAL
    ):
        _LOGGER.debug(
            "%s: %d of %d values could not be read within %.0f s",
            name,
            batch.unfinished,
            batch.requested,
            seconds,
        )
        return
    _LOGGER.warning(
        "%s: %d of %d values could not be read within %.0f s (the update "
        "interval); they keep their last value for now. "
        "Consider increasing the update interval to reduce load on the ETA terminal",
        name,
        batch.unfinished,
        batch.requested,
        seconds,
    )
    config[LAST_UNREAD_VALUES_WARNING_TIMESTAMP] = time.time()


class ValueRounds:
    """What a coordinator remembers between its rounds of reading values.

    A value that was not read in a round keeps its last value, until
    MAX_MISSED_UPDATES rounds in a row went by without one: then it is left
    out of the data, which makes its entities unavailable.
    """

    def __init__(self) -> None:  # noqa: D107
        # order of the requests, see BatchOrder
        self.order: BatchOrder = BatchOrder()
        # rounds in a row without a value, by uri
        self.missed: dict[str, int] = {}

    def note_read(self, uris: Iterable[str]) -> None:
        """Record values read outside a round (the fast poll)."""
        for uri in uris:
            self.missed.pop(uri, None)

    def keep_last(
        self,
        previous: Mapping[str, Any] | None,
        read: Mapping[str, Any],
        uris: Iterable[str],
    ) -> dict[str, Any]:
        """Return the data of a round: the values read, else the last ones."""
        previous = previous or {}
        data: dict[str, Any] = {}
        for uri in uris:
            if uri in read:
                data[uri] = read[uri]
                self.missed.pop(uri, None)
                continue
            missed = self.missed[uri] = self.missed.get(uri, 0) + 1
            if uri in previous and missed < MAX_MISSED_UPDATES:
                data[uri] = previous[uri]
            elif uri in previous:
                _LOGGER.info(
                    "No value for %s in %d updates in a row; its entities are "
                    "unavailable until it can be read again",
                    uri,
                    missed,
                )
        return data


class ETAErrorUpdateCoordinator(DataUpdateCoordinator[list[ETAError]]):
    """Class to manage fetching error data from the ETA terminal."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        """Initialize."""
        self.config = config
        self.host = config.get(CONF_HOST, "")
        self.port = config.get(CONF_PORT, "")
        self.session = async_get_clientsession(hass)
        self.max_parallel_requests = int(config.get(MAX_PARALLEL_REQUESTS, 5))
        self.request_semaphore = config.get(REQUEST_SEMAPHORE)

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=2 * int(config.get(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
            ),
        )

    def _create_eta_client(self):
        return EtaAPI(
            self.session,
            self.host,
            self.port,
            max_concurrent_requests=self.max_parallel_requests,
            request_semaphore=self.request_semaphore,
        )

    def _handle_error_events(self, new_errors: list[ETAError]):
        old_errors = self.data
        if old_errors is None:
            old_errors = []

        for error in old_errors:
            if error not in new_errors:
                self.hass.bus.async_fire(
                    "eta_webservices_error_cleared", event_data=error
                )

        for error in new_errors:
            if error not in old_errors:
                self.hass.bus.async_fire(
                    "eta_webservices_error_detected", event_data=error
                )

    async def _async_update_data(self) -> list[ETAError]:
        """Update data via library."""
        if _paused(self.config):
            # Skip updates while the coordinators are paused for an endpoint
            # (re)discovery; the entities keep their values.
            _LOGGER.debug("Skipping error update because coordinators are paused")
            return self.data or []

        eta_client = self._create_eta_client()

        try:
            async with timeout_at(_deadline(self)):
                errors = await eta_client.get_errors()
        except (ClientError, ExpatError, KeyError, TimeoutError) as err:
            # unreachable or an empty/invalid answer (e.g. 503 while the
            # terminal restarts): HA logs this once, not a traceback per poll
            raise UpdateFailed(f"ETA terminal not reachable: {err!r}") from err
        self._handle_error_events(errors)
        return errors


class ETASensorUpdateCoordinator(DataUpdateCoordinator[dict[str, float | str | bool]]):
    """Class to manage fetching data for normal sensor and switch entities."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        """Initialize."""
        self.config = config
        self.host = config.get(CONF_HOST, "")
        self.port = config.get(CONF_PORT, "")
        self.session = async_get_clientsession(hass)
        self.max_parallel_requests = int(config.get(MAX_PARALLEL_REQUESTS, 5))
        self.request_semaphore = config.get(REQUEST_SEMAPHORE)

        self.chosen_float_sensors: list[str] = config[CHOSEN_FLOAT_SENSORS]
        self.chosen_switches: list[str] = config[CHOSEN_SWITCHES]
        self.chosen_text_sensors: list[str] = config[CHOSEN_TEXT_SENSORS]
        self.chosen_writable_sensors: list[str] = config[CHOSEN_WRITABLE_SENSORS]

        self.all_float_sensors: dict[str, ETAEndpoint] = config[FLOAT_DICT]
        self.all_switches: dict[str, ETAEndpoint] = config[SWITCHES_DICT]
        self.all_text_sensors: dict[str, ETAEndpoint] = config[TEXT_DICT]
        self.all_writable_sensors: dict[str, ETAEndpoint] = config[WRITABLE_DICT]

        self.sensor_queries: dict[str, dict[str, str | bool]] = {}
        self.switch_queries: dict[str, tuple[str, int, int]] = {}
        self._build_queries()
        self._lock = _read_lock(config)
        self.rounds = ValueRounds()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=int(config.get(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
            ),
        )

    def _create_eta_client(self):
        return EtaAPI(
            self.session,
            self.host,
            self.port,
            max_concurrent_requests=self.max_parallel_requests,
            request_semaphore=self.request_semaphore,
        )

    def _build_queries(self) -> None:
        # Exclude float sensors that are also writable, they are handled by the writable coordinator.
        for sensor in self.chosen_float_sensors:
            if sensor + "_writable" in self.chosen_writable_sensors:
                continue
            if sensor not in self.all_float_sensors:
                continue
            endpoint = self.all_float_sensors[sensor]
            self.sensor_queries[sensor] = {
                "url": endpoint["url"],
                "force_number_handling": endpoint.get("endpoint_type")
                == ENDPOINT_TYPE_FORCED_NUMBER,
            }

        for sensor in self.chosen_text_sensors:
            if sensor not in self.all_text_sensors:
                continue
            endpoint = self.all_text_sensors[sensor]

            # These sensors are handled through the writable coordinator and are refreshed
            # immediately after user writes.
            if (
                sensor + "_writable" in self.chosen_writable_sensors
                and endpoint["unit"] == CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT
            ):
                continue

            self.sensor_queries[sensor] = {
                "url": endpoint["url"],
                "force_string_handling": endpoint["unit"] in CUSTOM_UNITS,
            }

        for sensor in self.chosen_writable_sensors:
            if sensor not in self.all_writable_sensors:
                continue
            endpoint = self.all_writable_sensors[sensor]
            if endpoint["unit"] not in _TIMESLOT_UNITS:
                continue
            self.sensor_queries[sensor] = {
                "url": endpoint["url"],
                "force_string_handling": True,
            }

        for switch in self.chosen_switches:
            if switch not in self.all_switches:
                continue
            endpoint = self.all_switches[switch]
            valid_values = endpoint["valid_values"]
            on_value = 1803
            off_value = 1802
            if isinstance(valid_values, dict):
                on_value = int(valid_values.get("on_value", on_value))
                off_value = int(valid_values.get("off_value", off_value))

            self.switch_queries[switch] = (endpoint["url"], on_value, off_value)

    async def _async_update_data(self) -> dict[str, float | str | bool]:
        """Update data via library."""
        if _paused(self.config):
            # Skip updates while the coordinators are paused for an endpoint
            # (re)discovery; the entities keep their values.
            _LOGGER.debug("Skipping sensor update because coordinators are paused")
            return self.data or {}

        start_time = time.monotonic()
        eta_client = self._create_eta_client()

        uri_sensor_queries: dict[str, dict[str, bool]] = {}
        # Multiple entities can point to the same URI; query each endpoint only once.
        for query in self.sensor_queries.values():
            if query["url"] not in uri_sensor_queries:
                uri_sensor_queries[str(query["url"])] = {}
            if query.get("force_string_handling", False):
                uri_sensor_queries[str(query["url"])]["force_string_handling"] = True
            if query.get("force_number_handling", False):
                uri_sensor_queries[str(query["url"])]["force_number_handling"] = True
        # Query shared switch URIs only once
        switch_uris = list(dict.fromkeys(q[0] for q in self.switch_queries.values()))
        # sensors and switches share one batch, so the same values are not
        # always the last ones
        requests = _requests(uri_sensor_queries, switch_uris)

        async with self._lock:
            batch = await eta_client.read_values(
                requests, _deadline(self), self.rounds.order
            )
        read: dict[str, Any] = _values_of(batch, _VALUE)
        read.update(_switch_states(_values_of(batch, _SWITCH), self.switch_queries))
        data = self.rounds.keep_last(
            self.data, read, dict.fromkeys(uri for _, uri in requests)
        )
        _warn_unread(self.config, "Sensor update", batch, self)

        elapsed = time.monotonic() - start_time
        if (
            # a round cut off at its deadline was warned about above
            not batch.unfinished
            and self.update_interval
            and elapsed > self.update_interval.total_seconds()
            and time.time() - self.config.get(LAST_COORDINATOR_WARNING_TIMESTAMP, 0)
            > COORDINATOR_WARNING_INTERVAL
        ):
            _LOGGER.warning(
                "Data update took %.2f seconds, which exceeds the configured update interval of %.0f seconds. Consider increasing the update interval to reduce load on the ETA terminal",
                elapsed,
                self.update_interval.total_seconds(),
            )
            self.config[LAST_COORDINATOR_WARNING_TIMESTAMP] = time.time()
        return data


class ETAWritableUpdateCoordinator(DataUpdateCoordinator[dict[str, float | str]]):
    """Class to manage fetching data from the ETA terminal."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        """Initialize."""
        self.config = config
        self.host = config.get(CONF_HOST, "")
        self.port = config.get(CONF_PORT, "")
        self.session = async_get_clientsession(hass)
        self.max_parallel_requests = int(config.get(MAX_PARALLEL_REQUESTS, 5))
        self.request_semaphore = config.get(REQUEST_SEMAPHORE)
        self.chosen_writable_sensors: list[str] = config[CHOSEN_WRITABLE_SENSORS]
        self.all_writable_sensors: dict[str, ETAEndpoint] = config[WRITABLE_DICT]
        self._lock = _read_lock(config)
        self.rounds = ValueRounds()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=int(config.get(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
            ),
        )

    def poll_uris(self) -> list[str]:
        """Return writable URIs in selection order, excluding sensor timeslots."""
        uris: dict[str, None] = {}
        for sensor in self.chosen_writable_sensors:
            endpoint = self.all_writable_sensors.get(sensor)
            if endpoint is not None and endpoint["unit"] not in _TIMESLOT_UNITS:
                uris[endpoint["url"]] = None
        return list(uris)

    def _create_eta_client(self):
        return EtaAPI(
            self.session,
            self.host,
            self.port,
            max_concurrent_requests=self.max_parallel_requests,
            request_semaphore=self.request_semaphore,
        )

    async def _async_update_data(self) -> dict[str, float | str]:
        """Update data via library."""
        if _paused(self.config):
            # Skip updates while the coordinators are paused for an endpoint
            # (re)discovery; the entities keep their values.
            _LOGGER.debug("Skipping writable update because coordinators are paused")
            return self.data or {}

        start_time = time.monotonic()

        eta_client = self._create_eta_client()
        uris = self.poll_uris()
        requests = _requests({}, writables=uris)

        async with self._lock:
            batch = await eta_client.read_values(
                requests, _deadline(self), self.rounds.order
            )
        data = self.rounds.keep_last(self.data, _values_of(batch, _WRITABLE), uris)
        _warn_unread(self.config, "Writable update", batch, self)

        elapsed = time.monotonic() - start_time
        if (
            # a round cut off at its deadline was warned about above
            not batch.unfinished
            and self.update_interval
            and elapsed > self.update_interval.total_seconds()
            and time.time() - self.config.get(LAST_COORDINATOR_WARNING_TIMESTAMP, 0)
            > COORDINATOR_WARNING_INTERVAL
        ):
            _LOGGER.warning(
                "Writable data update took %.2f seconds, which exceeds the configured update interval of %.0f seconds. Consider increasing the update interval to reduce load on the ETA terminal",
                elapsed,
                self.update_interval.total_seconds(),
            )
            self.config[LAST_COORDINATOR_WARNING_TIMESTAMP] = time.time()
        return data


class ETAPendingNodeCoordinator(DataUpdateCoordinator[bool]):
    """Periodically re-checks pending nodes and promotes them to float sensors when valid."""

    def __init__(
        self, hass: HomeAssistant, config: dict, entry: config_entries.ConfigEntry
    ) -> None:
        """Initialize."""
        self.config = config
        self.entry = entry
        self.host = config.get(CONF_HOST, "")
        self.port = config.get(CONF_PORT, "")
        self.session = async_get_clientsession(hass)
        self.max_parallel_requests = int(config.get(MAX_PARALLEL_REQUESTS, 5))
        self.request_semaphore = config.get(REQUEST_SEMAPHORE)
        # Keep a live reference so changes of the runtime config reach us automatically.
        self.pending_dict: dict[str, ETAEndpoint] = config.get(PENDING_DICT, {})
        self.rounds = ValueRounds()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=5 * int(config.get(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
            ),
            config_entry=entry,
        )

        # Dummy listener to ensure coordinator doesn't stop when no entities are attached.
        self.async_add_listener(lambda: None)

    def _create_eta_client(self):
        return EtaAPI(
            self.session,
            self.host,
            self.port,
            max_concurrent_requests=self.max_parallel_requests,
            request_semaphore=self.request_semaphore,
        )

    async def _async_update_data(self) -> bool:
        """Check pending nodes and promote any that have become valid."""
        if not self.pending_dict:
            return False

        if _paused(self.config):
            # Skip updates while the coordinators are paused for an endpoint
            # (re)discovery; the entities keep their values.
            _LOGGER.debug(
                "Skipping pending sensor update because coordinators are paused"
            )
            return False

        eta_client = self._create_eta_client()
        uris = list(dict.fromkeys(info["url"] for info in self.pending_dict.values()))
        deadline = _deadline(self)

        # Concurrent var-endpoint fetch — a numeric value means the node is now
        # valid. Nodes not read by the deadline are checked next time.
        batch = await eta_client.read_values(
            _requests({}, writables=uris), deadline, self.rounds.order
        )
        all_values = _values_of(batch, _WRITABLE)
        if batch.unfinished:
            _LOGGER.debug(
                "%d of %d pending nodes could not be checked within the update interval",
                batch.unfinished,
                batch.requested,
            )

        promoted: dict[str, ETAEndpoint] = {}
        for unique_key, endpoint_info in list(self.pending_dict.items()):
            uri = endpoint_info["url"]
            value = all_values.get(uri, None)
            if not isinstance(value, (int, float)):
                continue

            # Fetch (value, unit) so we can fully populate the ETAEndpoint.
            try:
                async with timeout_at(deadline):
                    live_value, live_unit = await eta_client.get_data(uri)
            except TimeoutError:
                _LOGGER.debug("Promotion of the pending nodes continues next time")
                break
            except (ClientError, ExpatError, KeyError, ValueError) as err:
                _LOGGER.debug("Pending node %s could not be read: %r", uri, err)
                continue
            updated: ETAEndpoint = {
                **endpoint_info,
                "value": live_value,
                "unit": live_unit,
            }
            promoted[unique_key] = updated

        if not promoted:
            return False

        # Build the effective config dict (data overridden by options, same as async_setup_entry).
        merged = {**self.entry.data}
        if self.entry.options:
            merged.update(self.entry.options)
        # Copy only the selection keys: identity keys (host, stable id, name)
        # must stay in entry.data, or a later rename would be undone by the
        # stale copy in the options. The copies keep entry.data unmodified.
        current: dict[str, Any] = {
            PENDING_DICT: dict(merged.get(PENDING_DICT) or {}),
            FLOAT_DICT: dict(merged.get(FLOAT_DICT) or {}),
            CHOSEN_PENDING_SENSORS: list(merged.get(CHOSEN_PENDING_SENSORS) or []),
            CHOSEN_FLOAT_SENSORS: list(merged.get(CHOSEN_FLOAT_SENSORS) or []),
        }

        for unique_key, endpoint in promoted.items():
            current.setdefault(PENDING_DICT, {}).pop(unique_key, None)
            self.pending_dict.pop(unique_key, None)
            current.setdefault(FLOAT_DICT, {})[unique_key] = endpoint

            # Auto-promote pre-selected pending sensors to CHOSEN_FLOAT_SENSORS.
            chosen_pending: list[str] = current.setdefault(CHOSEN_PENDING_SENSORS, [])
            if unique_key in chosen_pending:
                chosen_pending.remove(unique_key)
                current.setdefault(CHOSEN_FLOAT_SENSORS, []).append(unique_key)

            _LOGGER.info(
                "Pending sensor %s is now valid (unit=%s), promoting to float sensor",
                unique_key,
                endpoint["unit"],
            )

        # Persist as options — the existing options_update_listener triggers a reload.
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, **current}
        )
        return True


class ETAFastUpdateCoordinator(DataUpdateCoordinator[int]):
    """Reads the values shown on the plant card more often.

    It holds no entities: changed values go into the sensor and writable
    coordinators, whose entities then update, without touching their own
    schedule. Values are read exactly like the regular poll does.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict,
        entry: config_entries.ConfigEntry,
        sensor_coordinator: ETASensorUpdateCoordinator,
        writable_coordinator: ETAWritableUpdateCoordinator,
    ) -> None:
        """Initialize."""
        self.config = config
        self.entry = entry
        self.host = config.get(CONF_HOST, "")
        self.port = config.get(CONF_PORT, "")
        self.session = async_get_clientsession(hass)
        self.max_parallel_requests = int(config.get(MAX_PARALLEL_REQUESTS, 5))
        self.request_semaphore = config.get(REQUEST_SEMAPHORE)
        self._sensor = sensor_coordinator
        self._writable = writable_coordinator
        self._lock = _read_lock(config)
        self.rounds = ValueRounds()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=int(
                    config.get(FAST_UPDATE_INTERVAL, DEFAULT_FAST_UPDATE_INTERVAL)
                )
            ),
            config_entry=entry,
        )
        self._warned = False
        # no entities listen here; keep the schedule running
        self.remove_listener = self.async_add_listener(lambda: None)

    def _create_eta_client(self):
        return EtaAPI(
            self.session,
            self.host,
            self.port,
            max_concurrent_requests=self.max_parallel_requests,
            request_semaphore=self.request_semaphore,
        )

    def _queries(
        self,
    ) -> tuple[
        dict[str, dict[str, bool]],
        dict[str, tuple[str, int, int]],
        dict[str, dict[str, bool]],
    ]:
        """Split the card uris by the coordinator that owns them."""
        fast, dropped = async_fast_uris(self.hass, self.entry)
        if dropped and not self._warned:
            self._warned = True
            _LOGGER.warning(
                "%d entities with the ETA Fast Update label are not polled fast: "
                "at most %d values are, to keep the load on the ETA terminal low. "
                "They keep the regular update interval",
                dropped,
                FAST_UPDATE_MAX,
            )
        sensors: dict[str, dict[str, bool]] = {}
        for query in self._sensor.sensor_queries.values():
            if query["url"] in fast:
                flags = sensors.setdefault(query["url"], {})
                if query.get("force_string_handling", False):
                    flags["force_string_handling"] = True
                if query.get("force_number_handling", False):
                    flags["force_number_handling"] = True
        switches = {
            key: query
            for key, query in self._sensor.switch_queries.items()
            if query[0] in fast
        }
        writables: dict[str, dict[str, bool]] = {
            uri: {} for uri in self._writable.poll_uris() if uri in fast
        }
        return sensors, switches, writables

    @staticmethod
    def _merge(
        coordinator: ETASensorUpdateCoordinator | ETAWritableUpdateCoordinator,
        values: dict[str, Any],
    ) -> int:
        """Write changed values into a coordinator and notify its entities."""
        if coordinator.data is None:
            return 0
        coordinator.rounds.note_read(values)
        changed = {
            uri: value
            for uri, value in values.items()
            if uri not in coordinator.data or coordinator.data[uri] != value
        }
        if changed:
            coordinator.data = {**coordinator.data, **changed}
            coordinator.async_update_listeners()
        return len(changed)

    async def _async_update_data(self) -> int:
        """Read the card values; return how many changed."""
        if _paused(self.config):
            return 0
        # the regular poll is running or failed: skip this round
        if (
            self._lock.locked()
            or self._sensor.data is None
            or not self._sensor.last_update_success
        ):
            return 0
        sensors, switches, writables = self._queries()
        if not (sensors or switches or writables):
            return 0
        eta_client = self._create_eta_client()
        requests = _requests(
            sensors,
            dict.fromkeys(query[0] for query in switches.values()),
            writables,
        )
        # values not read in time are simply not updated by this round
        async with self._lock:
            batch = await eta_client.read_values(
                requests, _deadline(self), self.rounds.order
            )
        # do not warn about unread values in the fast update coordinator
        # It updates every 10 seconds and if hundreds of entities are added to HA,
        # it simply can't get the semaphore fast enough in some cases

        sensor_values: dict[str, Any] = _values_of(batch, _VALUE)
        sensor_values.update(_switch_states(_values_of(batch, _SWITCH), switches))
        writable_values = _values_of(batch, _WRITABLE)
        return self._merge(self._sensor, sensor_values) + self._merge(
            self._writable, writable_values
        )
