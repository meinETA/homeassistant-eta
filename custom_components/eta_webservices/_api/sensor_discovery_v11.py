"""API v1.1 specific sensor discovery implementation."""

import asyncio
import logging
import re

from .sensor_discovery_base import SensorDiscoveryBase
from .types import (
    DEFAULT_VALID_WRITABLE_VALUES,
    ENDPOINT_TYPE_FORCED_NUMBER,
    VALID_SWITCH_OFFSET_VALUES_V11,
    WRITABLE_SENSOR_UNITS,
    ETAEndpoint,
    ETAValidSwitchValues,
)

_LOGGER = logging.getLogger(__name__)


class SensorDiscoveryV11(SensorDiscoveryBase):
    """ETA API v1.1 specific sensor discovery implementation."""

    def _is_valid_loadtime_value(self, loadtime: str) -> bool:
        """Check if a string is a valid time in the format "1234h 53m"."""
        if loadtime == "":
            return False

        regex = r"^\d+h \d+m$"
        p = re.compile(regex)
        m = re.search(p, loadtime)

        return m is not None

    def _check_for_loadtime(self, endpoint_info: ETAEndpoint, raw_dict: dict):
        """Check if an endpoint is a loadtime and parse it."""
        if endpoint_info["unit"] == "" and self._is_valid_loadtime_value(
            str(endpoint_info["value"])
        ):
            value, _ = self._http.parse_data(raw_dict, force_number_handling=True)
            endpoint_info["unit"] = "s"
            endpoint_info["value"] = value
            endpoint_info["endpoint_type"] = ENDPOINT_TYPE_FORCED_NUMBER

    def _check_for_timeslot(self, endpoint_info: ETAEndpoint, raw_dict: dict):
        """Check if an endpoint is a timeslot and parse it."""
        if (
            endpoint_info["unit"] in ["", "°C"]
            and (
                ep_type := self._try_parse_timeslot(
                    raw_dict.get("@strValue", ""), endpoint_info["url"]
                )
            )
            is not None
        ):
            endpoint_info["value"] = raw_dict["@strValue"]
            endpoint_info["unit"] = ep_type
            endpoint_info["endpoint_type"] = "TIMESLOT"
            # the valid values are set in _parse_valid_writable_values

    def _is_switch(self, endpoint_info: ETAEndpoint, text_offset: str) -> bool:
        """Check if endpoint is a switch (v1.1 method)."""
        if (
            endpoint_info["unit"] == ""
            and text_offset.isdecimal()
            and int(text_offset) in VALID_SWITCH_OFFSET_VALUES_V11
        ):
            return True
        return False

    def _parse_switch_values(self, endpoint_info: ETAEndpoint, text_offset: str):
        """Parse switch values (v1.1 method)."""
        endpoint_info["valid_values"] = ETAValidSwitchValues(
            on_value=int(text_offset) + 1, off_value=int(text_offset)
        )
        # we have to assume the sensor is writable because we have no way of getting it from the API
        endpoint_info["is_writable"] = True

    def _is_writable(self, endpoint_info: ETAEndpoint) -> bool:
        """Check if endpoint is writable (v1.1 method)."""
        # API v1.1 lacks the necessary function to query detailed info about the endpoint
        # that's why we just check the unit to see if it is in the list of acceptable writable sensor units
        return endpoint_info["unit"] in WRITABLE_SENSOR_UNITS

    def _parse_valid_writable_values(self, endpoint_info: ETAEndpoint, raw_dict: dict):
        """Parse valid writable values (v1.1 uses defaults)."""
        # API v1.1 lacks the necessary function to query detailed info about the endpoint
        # that's why we have to assume sensible valid ranges for the endpoints based on their unit
        endpoint_info["valid_values"] = DEFAULT_VALID_WRITABLE_VALUES[
            endpoint_info["unit"]
        ].copy()
        endpoint_info["valid_values"]["dec_places"] = int(raw_dict["@decPlaces"])
        endpoint_info["valid_values"]["scale_factor"] = int(raw_dict["@scaleFactor"])
        endpoint_info["is_writable"] = True

    def _sanitize_duplicate_nodes(
        self,
        all_endpoints: dict[str, list[str]],
        endpoint_data: dict[str, tuple[float | str, str, dict]],
        deduplicated_uris: dict[str, str],
    ) -> int:
        """Sanitize duplicate nodes by removing invalid URIs (v1.1 version)."""
        nodes_to_check: list[tuple[str, list[str]]] = []
        for key, uris in all_endpoints.items():
            if len(uris) <= 1:
                continue
            uris_in_data = [uri for uri in uris if uri in endpoint_data]
            if len(uris_in_data) < 2:
                continue
            nodes_to_check.append((key, uris_in_data))

        if not nodes_to_check:
            return 0

        _LOGGER.debug(
            "Sanitizing duplicate nodes: found %d nodes with 2+ URIs",
            len(nodes_to_check),
        )

        uris_to_remove = []
        for key, uris in nodes_to_check:
            valid_uris = []
            invalid_uris = []

            for uri in uris:
                value = endpoint_data[uri][0]
                if value == "xxx":
                    invalid_uris.append(uri)
                else:
                    valid_uris.append(uri)

            if len(valid_uris) == 1 and len(invalid_uris) > 0:
                uris_to_remove.extend(invalid_uris)
                _LOGGER.debug(
                    "Node %s: keeping URI %s, removing %d invalid URIs",
                    key,
                    valid_uris[0],
                    len(invalid_uris),
                )
            elif len(valid_uris) == 0:
                _LOGGER.debug(
                    "Node %s: all %d URIs invalid, keeping all", key, len(invalid_uris)
                )
            elif len(valid_uris) > 1:
                _LOGGER.debug(
                    "Node %s: multiple valid URIs (%d), keeping all",
                    key,
                    len(valid_uris),
                )
                # rename the keys of the valid URIs to make sure they are unique
                # by adding a suffix like the URI to the key in deduplicated_uris
                for uri in valid_uris:
                    deduplicated_uris[uri] = f"{key}__dedup_{uri.replace('/', '_')}"

        removed_count = 0
        for uri in set(uris_to_remove):
            if uri in endpoint_data:
                del endpoint_data[uri]
                removed_count += 1

        return removed_count

    # runlength w/o optimizations: 78s
    # runlength w/ optimizations (sem=1): 77s
    # runlength w/ optimizations (sem=2): 43s
    # runlength w/ optimizations (sem=3): 25s
    # runlength w/ optimizations (sem=4): 19s
    # runlength w/ optimizations (sem=5): 15s
    # runlength w/ optimizations (sem=10): 7s

    async def get_all_sensors(
        self, float_dict, switches_dict, text_dict, writable_dict, pending_dict
    ):
        """Enumerate all sensors using v1.1 methods."""
        self.unread_endpoints = {}
        self._emit_progress("Loading endpoint list", 0.05)
        self._http.num_duplicates = 0
        all_endpoints = await self._http.get_sensors_dict()
        _LOGGER.debug("Got list of all endpoints: %s", all_endpoints)

        # Flatten and deduplicate URIs
        deduplicated_uris = {}
        total_uris = 0
        for key, uri_list in all_endpoints.items():
            for uri in uri_list:
                total_uris += 1
                if uri not in deduplicated_uris:
                    deduplicated_uris[uri] = key
                else:
                    _LOGGER.debug(
                        "Skipping duplicate URI %s (key: %s, already have key: %s)",
                        uri,
                        key,
                        deduplicated_uris[uri],
                    )

        _LOGGER.debug(
            "Got %d endpoints total, %d unique URIs", total_uris, len(deduplicated_uris)
        )
        _LOGGER.debug(
            "Found %d duplicate keys with multiple URIs", self._http.num_duplicates
        )
        self._emit_progress(f"Loaded {len(deduplicated_uris)} unique endpoints", 0.1)

        async def fetch_data_limited(uri):
            try:
                return uri, await self._http.get_data_plus_raw(uri)
            except Exception as err:  # noqa: BLE001
                return uri, err

        data_tasks = [
            asyncio.create_task(fetch_data_limited(uri)) for uri in deduplicated_uris
        ]

        endpoint_data: dict[str, tuple[float | str, str, dict]] = {}
        data_failed: dict[str, BaseException] = {}
        total_data_tasks = len(data_tasks)
        progress_step = max(1, total_data_tasks // 20) if total_data_tasks else 1

        try:
            for completed_data_tasks, task in enumerate(
                asyncio.as_completed(data_tasks), 1
            ):
                uri, result = await task
                if isinstance(result, Exception):
                    _LOGGER.debug("Failed to get data for %s: %s", uri, str(result))
                    data_failed[uri] = result
                else:
                    endpoint_data[uri] = result
                if (
                    completed_data_tasks == total_data_tasks
                    or completed_data_tasks % progress_step == 0
                ):
                    progress = 0.1 + (
                        0.85 * completed_data_tasks / max(total_data_tasks, 1)
                    )
                    self._emit_progress(
                        f"Reading endpoint values {completed_data_tasks}/{total_data_tasks}",
                        progress,
                    )
        except asyncio.CancelledError:
            await self._cancel_tasks(data_tasks)
            raise

        await self._retry_failed(
            data_failed, self._http.get_data_plus_raw, endpoint_data, "var"
        )

        # Sanitize duplicates
        self._emit_progress("Resolving duplicate endpoints", 0.95)
        removed_count = self._sanitize_duplicate_nodes(
            all_endpoints, endpoint_data, deduplicated_uris
        )
        if removed_count > 0:
            _LOGGER.info("Removed %d invalid URIs from duplicate nodes", removed_count)

        # Process endpoints
        self._emit_progress("Classifying discovered entities", 0.98)
        for uri, key in deduplicated_uris.items():
            if uri not in endpoint_data:
                continue

            value, unit, raw_dict = endpoint_data[uri]

            try:
                endpoint_info = ETAEndpoint(
                    url=uri,
                    valid_values=None,
                    friendly_name=self._get_friendly_name(key),
                    unit=unit,
                    # Fallback: declare all endpoints as text sensors.
                    # If the unit is in the list of known units, the sensor will be detected as a float sensor anyway.
                    endpoint_type="TEXT",
                    value=value,
                    is_writable=False,
                    is_invalid=raw_dict.get("@strValue") == "xxx",
                )

                if endpoint_info["is_invalid"]:
                    _LOGGER.debug(
                        "Skipping potentially invalid endpoint %s (URI: %s)", key, uri
                    )
                    continue

                if self._stable_id:
                    unique_key = (
                        "eta_"
                        + self._stable_id
                        + "_"
                        + uri.strip("/").replace("/", "_")
                    )
                else:
                    unique_key = (
                        "eta_"
                        + self._http.host.replace(".", "_")
                        + "_"
                        + key.lower().replace(" ", "_")
                    )

                # we have to check for timeslot sensors based on the raw strValue
                # do this check before the writable check to make sure we also add their writable variants
                self._check_for_timeslot(endpoint_info, raw_dict)

                if self._is_writable(endpoint_info):
                    _LOGGER.debug("Adding %s as writable sensor", uri)
                    # this is checked separately because all writable sensors are registered as both a sensor entity and a number entity
                    # add a suffix to the unique id to make sure it is still unique in case the sensor is selected in the writable list and in the sensor list
                    writable_key = unique_key + "_writable"
                    if writable_key not in writable_dict:
                        self._parse_valid_writable_values(endpoint_info, raw_dict)
                        writable_dict[writable_key] = endpoint_info
                    else:
                        _LOGGER.debug(
                            "Skipping duplicate writable sensor %s", writable_key
                        )

                # loadtime sensors send an empty unit on API 1.1, so we have to check for them explicitely
                # also, we have to do this check after the writable check because fullload sensors are never writable
                self._check_for_loadtime(endpoint_info, raw_dict)

                if self._is_float_sensor(endpoint_info):
                    _LOGGER.debug("Adding %s as float sensor", uri)
                    if unique_key not in float_dict:
                        float_dict[unique_key] = endpoint_info
                    else:
                        _LOGGER.debug("Skipping duplicate float sensor %s", unique_key)
                elif self._is_switch(endpoint_info, raw_dict["@advTextOffset"]):
                    _LOGGER.debug("Adding %s as switch", uri)
                    if unique_key not in switches_dict:
                        self._parse_switch_values(
                            endpoint_info, raw_dict["@advTextOffset"]
                        )
                        switches_dict[unique_key] = endpoint_info
                    else:
                        _LOGGER.debug("Skipping duplicate switch %s", unique_key)
                elif self._is_text_sensor(endpoint_info) and value != "":
                    _LOGGER.debug("Adding %s as text sensor", uri)
                    # Ignore enpoints with an empty value
                    # This has to be the last branch for the above fallback to work
                    if unique_key not in text_dict:
                        text_dict[unique_key] = endpoint_info
                    else:
                        _LOGGER.debug("Skipping duplicate text sensor %s", unique_key)
                else:
                    _LOGGER.debug("Not adding endpoint %s: Unknown type", uri)

            except Exception:
                _LOGGER.debug("Invalid endpoint %s", uri, exc_info=True)

        valid_endpoints = (
            len(float_dict) + len(switches_dict) + len(text_dict) + len(writable_dict)
        )
        _LOGGER.info(
            "Sensor enumeration complete: %d valid sensors from %d unique URIs (%d total URIs, %d duplicate keys)",
            valid_endpoints,
            len(deduplicated_uris),
            total_uris,
            self._http.num_duplicates,
        )
        self._log_unread_endpoints()
        self._emit_progress(
            f"Done: {valid_endpoints} entities discovered",
            1.0,
        )
