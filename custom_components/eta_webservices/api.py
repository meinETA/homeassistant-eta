"""Handle all low-level API calls for ETA Sensors.

This module provides a unified API for the ETA integration, with automatic
version detection and routing to the appropriate sensor discovery implementation.
"""

import asyncio
from collections.abc import Callable, Mapping
import logging
from typing import Any

from aiohttp import ClientSession
from packaging import version
import xmltodict

from ._api.api_client import APIClient, EtaReadOnlyError
from ._api.batch import UNFINISHED, BatchOrder, K, ValueBatch, ValueRequest, read_batch  # noqa: F401
from ._api.raw_http import STATUS_IGNORED_MARKER, is_status_ignored_response  # noqa: F401
from ._api.retry import (  # noqa: F401
    FAILED_RAW_RESPONSE_ATTRIBUTE,
    failed_raw_response,
    is_failed_raw_response,
    retry_failed_requests,
    summarize_errors,
)
from ._api.sensor_discovery_v11 import SensorDiscoveryV11
from ._api.sensor_discovery_v12 import EtaVarinfoUnavailableError, SensorDiscoveryV12

# Re-export types for backward compatibility
from ._api.types import (  # noqa: F401
    DEFAULT_VALID_WRITABLE_VALUES,
    ENDPOINT_TYPE_FORCED_NUMBER,
    FLOAT_SENSOR_UNITS,
    WRITABLE_SENSOR_UNITS,
    ETAEndpoint,
    ETAError,
    ETAValidSwitchValues,
    ETAValidWritableValues,
    MenuNode,
)

_LOGGER = logging.getLogger(__name__)

# timeout of the API version check at the start of a discovery, in seconds
API_VERSION_CHECK_TIMEOUT = 20


class EtaApiVersionCheckError(Exception):
    """The API version could not be determined, so the discovery cannot start."""


class EtaAPI:
    """Unified API for ETA communication.

    This class provides the main interface for communicating with ETA heating systems.
    It automatically detects the API version and delegates sensor discovery to the
    appropriate version-specific implementation.
    """

    def __init__(
        self,
        session: ClientSession,
        host: str,
        port: int,
        max_concurrent_requests: int = 5,
        request_semaphore: asyncio.Semaphore | None = None,
        read_only: bool = True,
    ) -> None:
        """Initialize the ETA API.

        :param session: aiohttp ClientSession for HTTP requests
        :param host: Hostname or IP address of the ETA device
        :param port: Port number of the ETA API
        :param max_concurrent_requests: Maximum number of concurrent API requests
        :param request_semaphore: asyncio.Semaphore to limit concurrent requests
        :param read_only: make every write fail with EtaReadOnlyError. On by
            default, so a caller that writes must pass read_only=False (or the
            entry's mode) explicitly.
        """
        self._http = APIClient(
            session,
            host,
            port,
            max_concurrent_requests=max_concurrent_requests,
            request_semaphore=request_semaphore,
            read_only=read_only,
        )
        # set by get_all_sensors if the terminal reports API v1.2 but no
        # varinfo request could be read, so the compatibility discovery was used
        self.varinfo_fallback = False

    def _raise_if_read_only(self) -> None:
        """Refuse a write in read-only mode."""
        if self._http.read_only:
            raise EtaReadOnlyError

    async def get_all_sensors(
        self,
        force_legacy_mode: bool,
        float_dict: dict,
        switches_dict: dict,
        text_dict: dict,
        writable_dict: dict,
        pending_dict: dict,
        progress_callback: Callable[[str, float | None], None] | None = None,
        stable_id: str | None = None,
        menu_tree: list[MenuNode] | None = None,
        raw_responses: dict[str, str] | None = None,
        unread_endpoints: dict[str, BaseException] | None = None,
    ) -> bool:
        """Enumerate all possible sensors on the ETA API.

        Automatically routes to the appropriate version implementation based on
        the detected API version.

        :param force_legacy_mode: Set to true to force the use of the old API mode
        :param float_dict: Dictionary which will be filled with all float sensors
        :param switches_dict: Dictionary which will be filled with all switch sensors
        :param text_dict: Dictionary which will be filled with all text sensors
        :param writable_dict: Dictionary which will be filled with all writable sensors
        :param pending_dict: Dictionary which will be filled with pending sensors (v1.2 only)
        :param progress_callback: Optional callback to report progress, takes a message and a progress value between 0 and 1
        :param menu_tree: Optional list which will be filled with the menu tree the discovery was based on
        :param raw_responses: Optional dict which will be filled with the raw text of every response read, by path (for get_all_raw_responses)
        :param unread_endpoints: Optional dict which will be filled with the URIs which could not be read even after the retries (terminal not reachable), with their last error
        :return: True if the new API version was used, false if the legacy discovery mode was used
            (also for a v1.2 terminal whose varinfo endpoint could not be read, then
            self.varinfo_fallback is set)
        :rtype: boolean
        :raises EtaApiVersionCheckError: If the API version check fails or times out (not with force_legacy_mode)
        """
        # every response text read meanwhile goes to raw_responses
        self._http.raw_responses = raw_responses
        self.varinfo_fallback = False
        try:
            if progress_callback is not None:
                progress_callback("Checking ETA API version", 0.01)

            is_new_api = False
            if not force_legacy_mode:
                # A failed check fails the discovery: guessing the legacy mode
                # would classify the values of a v1.2 terminal differently.
                try:
                    # Avoid long "no progress" stalls before discovery starts.
                    is_new_api = await asyncio.wait_for(
                        self.is_correct_api_version(),
                        timeout=API_VERSION_CHECK_TIMEOUT,
                    )
                except TimeoutError as err:
                    raise EtaApiVersionCheckError(
                        f"ETA API version check timed out after {API_VERSION_CHECK_TIMEOUT} s"
                    ) from err
                except Exception as err:
                    raise EtaApiVersionCheckError(
                        f"ETA API version check failed: {err!r}"
                    ) from err

            if is_new_api:
                # New version with varinfo endpoint detected
                if progress_callback is not None:
                    progress_callback("Using ETA API v1.2 discovery mode", 0.05)
                sensor_discovery = SensorDiscoveryV12(
                    self._http, progress_callback=progress_callback, stable_id=stable_id
                )
                try:
                    await sensor_discovery.get_all_sensors(
                        float_dict,
                        switches_dict,
                        text_dict,
                        writable_dict,
                        pending_dict,
                    )
                except EtaVarinfoUnavailableError as err:
                    # the dicts are still empty, see EtaVarinfoUnavailableError
                    _LOGGER.warning(
                        "The terminal reports API v1.2, but %s; using the "
                        "compatibility discovery instead",
                        err,
                    )
                    is_new_api = False
                    self.varinfo_fallback = True

            if not is_new_api:
                # varinfo not available -> fall back to compatibility mode
                if progress_callback is not None:
                    progress_callback(
                        "varinfo endpoint not readable, using ETA compatibility discovery mode"
                        if self.varinfo_fallback
                        else "Using ETA compatibility discovery mode",
                        0.05,
                    )
                sensor_discovery = SensorDiscoveryV11(
                    self._http, progress_callback=progress_callback, stable_id=stable_id
                )
                await sensor_discovery.get_all_sensors(
                    float_dict, switches_dict, text_dict, writable_dict, pending_dict
                )
            if menu_tree is not None:
                menu_tree.extend(self._http.menu_tree)
            if unread_endpoints is not None:
                unread_endpoints.update(sensor_discovery.unread_endpoints)
            return is_new_api
        finally:
            self._http.raw_responses = None

    async def does_endpoint_exists(self):
        """Returns true if the ETA API is accessible."""
        try:
            await self._http.get_menu()
        except Exception:  # noqa: BLE001
            return False
        return True

    async def get_api_version(self):
        """Get the version of the ETA API as a raw string.

        :return: Version of the ETA API
        :rtype: Version
        """
        text = await self._http.get_text("/user/api")
        return version.parse(xmltodict.parse(text)["eta"]["api"]["@version"])

    async def is_correct_api_version(self):
        """Returns true if the ETA API version is v1.2 or higher."""
        eta_version = await self.get_api_version()
        required_version = version.parse("1.2")

        return eta_version >= required_version

    async def get_data(
        self,
        uri: str,
        force_number_handling: bool = False,
        force_string_handling: bool = False,
    ):
        """Request the data from a API URL.

        :param uri: ETA API url suffix, like /120/1/123
        :param force_number_handling: Set to true if the data should be treated as a number even if its unit is not in the list of valid float sensors
        :param force_string_handling: Set to true if the data should be treated as a string regardless of its unit
        :return: Parsed data as a Tuple[Value, Unit]
        :rtype: Tuple[Any,str]
        """
        return await self._http.get_data(
            uri,
            force_number_handling=force_number_handling,
            force_string_handling=force_string_handling,
        )

    async def get_all_data(self, sensor_list: dict[str, dict[str, bool]]):
        """Get all data from all endpoints.

        :param sensor_list: Dict[url, Dict[str, bool]] of sensors to query the data for
        :return: List of all data
        :rtype: Dict[str, Any]
        """
        return await self._http.get_all_data(sensor_list)

    async def read_value(self, request: ValueRequest) -> Any:
        """Read one value, or the raw state of a switch."""
        if request.switch:
            return await self.get_switch_state(request.uri)
        value, _ = await self._http.get_data(
            request.uri,
            force_number_handling=request.force_number_handling,
            force_string_handling=request.force_string_handling,
        )
        return value

    async def read_values(
        self,
        requests: Mapping[K, ValueRequest],
        deadline: float | None = None,
        order: BatchOrder[K] | None = None,
    ) -> ValueBatch[K]:
        """Read values and switch states concurrently until a deadline.

        Values not read by the deadline are cancelled and left out, as are
        the failed ones (logged at debug level).

        :param requests: Values to read, by any key
        :param deadline: Event loop time (loop.time()) to give up at, None to wait for all
        :param order: Order of repeated batches (see BatchOrder); updated with the outcome
        :return: The values read, by key, and the ones not finished
        """
        batch = await read_batch(requests, self.read_value, deadline, order)
        for key, err in batch.failed.items():
            _LOGGER.debug("Failed to read %s: %r", requests[key].uri, err)
        return batch

    async def get_menu(self):
        """Request the menu from the ETA API, which includes links to all possible sensors."""
        return await self._http.get_menu()

    async def get_menu_tree(self) -> list[MenuNode]:
        """Request the menu from the ETA API and return it as a tree of nodes."""
        return self._http.build_menu_tree(await self._http.get_menu())

    async def get_raw_response(self, suffix: str) -> str:
        """Request an API endpoint and return the raw response text.

        A response read ignoring an invalid status line ends with a marker
        comment (see is_status_ignored_response).

        :param suffix: Full path of the endpoint, like /user/var/120/1/123
        :return: Raw (XML) response text
        :rtype: str
        """
        return await self._http.get_raw_text(suffix)

    async def get_all_raw_responses(
        self,
        progress_callback: Callable[[str, float | None], None] | None = None,
        known: Mapping[str, str] | None = None,
        retry_rounds: int | None = None,
        retry_delay: float | None = None,
    ) -> dict[str, str]:
        """Request the menu and the varinfo and var endpoints of all its URIs.

        Requests which failed because the terminal could not be reached are
        retried one at a time (see _api/retry.py). A var or varinfo endpoint
        which still fails gets a placeholder response
        (see failed_raw_response) and a warning is logged; a failed /user/api is
        left out. A failed menu request raises. If this coroutine is cancelled,
        all queued and running requests are cancelled as well.

        :param progress_callback: Optional callback to report progress, takes a message and a progress value between 0 and 1
        :param known: Responses already read, by path (like the raw_responses of a discovery); only the missing ones are requested
        :param retry_rounds: Number of retry rounds for failed requests (default retry.RETRY_ROUNDS)
        :param retry_delay: Delay before the first retry round in seconds, multiplied by the round number for the later ones (default retry.RETRY_DELAY)
        :return: Mapping from the requested path (like /user/var//120/1/123) to the raw response text
        :rtype: Dict[str, str]
        """
        known = known or {}
        # the menu of the discovery, so the URIs are the ones it read
        menu_xml = known.get("/user/menu") or await self.get_raw_response("/user/menu")
        responses: dict[str, str] = {"/user/menu": menu_xml}
        failed: dict[str, BaseException] = {}
        fetched: dict[str, str] = {}
        if "/user/api" in known:
            responses["/user/api"] = known["/user/api"]
        else:
            try:
                responses["/user/api"] = await self.get_raw_response("/user/api")
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Failed to get raw response for /user/api: %r", err)
                failed["/user/api"] = err

        uris = self._http.extract_uris(xmltodict.parse(menu_xml))
        all_suffixes = [
            f"/user/{kind}/{uri}" for uri in uris for kind in ("varinfo", "var")
        ]
        suffixes = [suffix for suffix in all_suffixes if suffix not in known]
        if known:
            _LOGGER.debug(
                "%d of %d endpoints known from the discovery, requesting %d",
                len(all_suffixes) - len(suffixes),
                len(all_suffixes),
                len(suffixes),
            )
        total = len(suffixes)
        done = 0
        last_step = -1

        def _on_done(_task: asyncio.Future) -> None:
            nonlocal done, last_step
            done += 1
            step = done * 10 // total
            if progress_callback is not None and step > last_step:
                last_step = step
                progress_callback(
                    f"Requested {done} of {total} endpoints", done / total
                )

        tasks = [
            asyncio.ensure_future(self.get_raw_response(suffix)) for suffix in suffixes
        ]
        for task in tasks:
            task.add_done_callback(_on_done)

        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.CancelledError:
            for task in tasks:
                task.cancel()
            # Let the cancelled requests unwind before passing on the cancellation.
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

        for suffix, result in zip(suffixes, results, strict=True):
            if isinstance(result, BaseException):
                _LOGGER.debug("Failed to get raw response for %s: %r", suffix, result)
                failed[suffix] = result
            else:
                fetched[suffix] = result

        if failed:
            # retry failed requests
            await retry_failed_requests(
                failed,
                self.get_raw_response,
                fetched,
                "Raw data collection",
                progress_callback,
                rounds=retry_rounds,
                delay=retry_delay,
            )
            if "/user/api" in fetched:
                responses["/user/api"] = fetched.pop("/user/api")
        if failed:
            # log requests which also failed the retry
            requested = total if "/user/api" in known else total + 1
            _LOGGER.warning(
                "Raw data collection: %d of %d requests still failed after the retries (%s), "
                "they are stored as failed responses",
                len(failed),
                requested,
                summarize_errors(failed),
            )
            _LOGGER.debug("Failed requests: %s", ", ".join(failed))

        # in the order of the menu, as without known responses
        for suffix in all_suffixes:
            if suffix in known:
                responses[suffix] = known[suffix]
            elif suffix in fetched:
                responses[suffix] = fetched[suffix]
            else:
                responses[suffix] = failed_raw_response(suffix, failed[suffix])
        return responses

    async def get_errors(self):
        """Request a list of active errors from the ETA system.

        :return: List of active errors
        :rtype: List[ETAError]
        """
        data = await self._http.get_request("/user/errors")
        text = await data.text()
        parsed = xmltodict.parse(text)
        if "fub" in parsed["eta"]["errors"]:
            data = parsed["eta"]["errors"]["fub"]
        else:
            data = []

        return self._http.parse_errors(data)

    async def get_switch_state(self, uri: str):
        """Get the raw state of a switch sensor.

        :param uri: URL suffix of the switch sensor
        :return: Raw switch value, like 1802
        :rtype: int
        """
        data = await self._http.get_request("/user/var/" + str(uri))
        text = await data.text()
        data = xmltodict.parse(text)["eta"]["value"]
        return int(data["#text"])

    async def get_all_switch_states(self, switch_uris: list[str]):
        """Get switch states from all endpoints.

        :param switch_uris: List of switch endpoint URIs
        :return: Mapping from URI to raw switch state (or exception)
        :rtype: Dict[str, Any]
        """
        tasks = [self.get_switch_state(uri) for uri in switch_uris]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        return dict(zip(switch_uris, results, strict=False))

    async def set_switch_state(self, uri: str, state: int):
        """Set the state of a switch sensor.

        :param uri: URL suffix of the switch sensor
        :param state: Raw switch state value, like 1802
        :return: True on success, False on failure
        :rtype: boolean
        :raises EtaReadOnlyError: in read-only mode
        """
        self._raise_if_read_only()
        data = {"value": state}
        response = await self._http.post_request("/user/var/" + str(uri), data)
        text = await response.text()
        parsed = xmltodict.parse(text)

        # Check if response contains success element
        if "success" in parsed.get("eta", {}):
            return True

        _LOGGER.error(
            "ETA Integration - could not set state of switch. Got invalid result: %s",
            text,
        )

        return False

    async def write_endpoint(
        self,
        uri: str,
        value: float | None = None,
        begin: int | None = None,
        end: int | None = None,
    ):
        """Writa a raw value to a writable sensor.

        :param uri: URL suffix of the writable sensor
        :param value: Raw value of the sensor
        :param begin: Optional begin time, used for some sensors
        :param end: Optional end time, used for some sensors
        :return: True on success, False on failure or error
        :rtype: boolean
        :raises EtaReadOnlyError: in read-only mode
        """
        self._raise_if_read_only()
        data = {}
        if value is not None:
            data["value"] = value
        if begin is not None:
            data["begin"] = begin
        if end is not None:
            data["end"] = end
        response = await self._http.post_request("/user/var/" + str(uri), data)
        text = await response.text()
        parsed = xmltodict.parse(text)

        # Check if response contains success element (not error or invalid)
        if "success" in parsed.get("eta", {}):
            return True

        if "error" in parsed.get("eta", {}):
            _LOGGER.error(
                "ETA Integration - could not set write value to endpoint. Terminal returned: %s",
                parsed["eta"]["error"],
            )
            return False

        _LOGGER.error(
            "ETA Integration - could not set write value to endpoint. Got invalid result: %s",
            text,
        )
        return False
