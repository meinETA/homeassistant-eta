"""Abstract base class for sensor discovery implementations."""

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Awaitable, Callable
import logging
import re
from typing import TypeVar

from ..const import (  # noqa: TID252
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
    CUSTOM_UNITS,
)
from .api_client import APIClient
from .retry import (
    failed_raw_response,
    is_transient_error,
    retry_failed_requests,
    summarize_errors,
)
from .types import FLOAT_SENSOR_UNITS, ETAEndpoint

_LOGGER = logging.getLogger(__name__)

_T = TypeVar("_T")


class SensorDiscoveryBase(ABC):
    """Abstract base class for version-specific sensor discovery."""

    def __init__(
        self,
        http_client: APIClient,
        progress_callback: Callable[[str, float | None], None] | None = None,
        stable_id: str | None = None,
    ) -> None:
        """Initialize sensor discovery.

        :param http_client: HTTPClient instance for API calls
        :param progress_callback: Optional callback for progress updates
        """
        self._http = http_client
        self._progress_callback = progress_callback
        self._stable_id = stable_id
        # URIs which could not be read even after the retries (terminal not
        # reachable), with the last error; filled by get_all_sensors
        self.unread_endpoints: dict[str, BaseException] = {}

    def _emit_progress(self, message: str, progress: float | None = None) -> None:
        """Emit discovery progress update if a callback is registered."""
        if self._progress_callback is None:
            return
        self._progress_callback(message, progress)

    @staticmethod
    async def _cancel_tasks(tasks: list[asyncio.Task]) -> None:
        """Cancel still running child tasks and wait until they are finished.

        Used when the discovery itself is cancelled (unload, shutdown, aborted
        flow), so no orphaned requests keep hitting the ETA terminal.
        """
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _retry_failed(
        self,
        failed: dict[str, BaseException],
        request: Callable[[str], Awaitable[_T]],
        results: dict[str, _T],
        endpoint: str,
    ) -> None:
        """Retry the requests which failed with a transient error.

        The successful ones move from failed to results. The URIs which still
        failed with a transient error are added to self.unread_endpoints, and
        their requests get a placeholder in the recorded raw responses: the raw
        data collection afterwards keeps it instead of requesting them again,
        so the raw data show what the discovery got.

        :param endpoint: Endpoint of the requests, "varinfo" or "var"
        """
        if not any(is_transient_error(err) for err in failed.values()):
            return
        await retry_failed_requests(
            failed,
            request,
            results,
            f"Discovery ({endpoint})",
            self._progress_callback,
        )
        for uri, err in failed.items():
            if not is_transient_error(err):
                continue
            self.unread_endpoints[uri] = err
            if self._http.raw_responses is not None:
                suffix = f"/user/{endpoint}/{uri}"
                self._http.raw_responses[suffix] = failed_raw_response(
                    suffix, err, "discovery"
                )

    def _log_unread_endpoints(self) -> None:
        """Log a warning if endpoints could not be read."""
        if not self.unread_endpoints:
            return
        _LOGGER.warning(
            "Discovery: %d endpoints could not be read even after the retries (%s), "
            "their entities are missing. Start a rediscovery once the terminal is "
            "reachable again",
            len(self.unread_endpoints),
            summarize_errors(self.unread_endpoints),
        )
        _LOGGER.debug("Unread endpoints: %s", ", ".join(self.unread_endpoints))

    # Concrete methods (shared by all versions)

    def _is_float_sensor(self, endpoint_info: ETAEndpoint) -> bool:
        """Check if endpoint is a float sensor."""
        return endpoint_info["unit"] in FLOAT_SENSOR_UNITS

    def _is_text_sensor(self, endpoint_info: ETAEndpoint) -> bool:
        """Check if endpoint is a text sensor."""
        # all custom units are text sensors right now
        return endpoint_info["unit"] in CUSTOM_UNITS or (
            endpoint_info["unit"] == "" and endpoint_info["endpoint_type"] == "TEXT"
        )

    def _is_valid_timeslot_time(self, time: str) -> bool:
        """Check if a string is a valid time in the format "HH:MM" (0:00 - 24:00)."""
        if time == "":
            return False

        regex = "^((([01]?[0-9]|2[0-3]):[0-5][0-9])|24:00)$"
        p = re.compile(regex)
        m = re.search(p, time)

        return m is not None

    def _is_number(self, input: str) -> bool:
        """Check if a string can be parsed as a number."""
        try:
            float(input.replace(",", "."))
        except ValueError:
            return False
        else:
            return True

    def _parse_timeslot_value(self, value: str) -> tuple[str, str, str | None]:
        """Parse a timeslot value string.

        Args:
            value: String in format "HH:MM - HH:MM" or "HH:MM - HH:MM <number>"

        Returns:
            Tuple of (start_time, end_time, optional_value)
            where optional_value is None if not present
        """
        # Split by " - " to separate start time from the rest
        parts = value.split("-")
        if len(parts) != 2:
            return "", "", None  # Invalid format

        start_time = parts[0].strip()

        # Split the second part by space to get end time and optional value
        end_parts = parts[1].strip().split()
        end_time = end_parts[0]

        # Check if there's a third value
        optional_value = end_parts[1] if len(end_parts) > 1 else None

        return start_time, end_time, optional_value

    def _try_parse_timeslot(self, value: str, uri: str) -> str | None:
        """Check if a string is a valid timeslot in the format "HH:MM - HH:MM" or "HH:MM - HH:MM <number>"."""
        start_time, end_time, optional_value = self._parse_timeslot_value(value)

        # Validate start and end times
        if not self._is_valid_timeslot_time(
            start_time
        ) or not self._is_valid_timeslot_time(end_time):
            return None

        # If there's an optional value, check if it's numeric
        if optional_value is not None and not self._is_number(optional_value):
            _LOGGER.warning(
                "Invalid optional number in timeslot for %s: Expected number, got %s",
                uri,
                optional_value,
            )
            return None

        return (
            CUSTOM_UNIT_TIMESLOT
            if optional_value is None
            else CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
        )

    def _get_friendly_name(self, key: str) -> str:
        """Generate friendly name from key."""
        # remove the part that starts with "__dedup_" from the end of the key if it exists
        if "__dedup_" in key:
            key = key.rsplit("__dedup_", maxsplit=1)[0]
        components = key.split("_")[1:]  # The first part is always empty
        return " > ".join(components)

    # Abstract methods (must be implemented by subclasses)

    @abstractmethod
    def _is_switch(self, endpoint_info: ETAEndpoint, text_offset: str) -> bool:
        """Check if endpoint is a switch.

        :param endpoint_info: Endpoint metadata
        :param text_offset: 'advTextOffset' value
        :return: True if switch
        """

    @abstractmethod
    def _is_writable(self, endpoint_info: ETAEndpoint) -> bool:
        """Check if endpoint is writable.

        :param endpoint_info: Endpoint metadata
        :return: True if writable
        """

    @abstractmethod
    def _parse_switch_values(self, endpoint_info: ETAEndpoint, text_offset: str):
        """Parse and populate switch valid values.

        :param endpoint_info: Endpoint metadata (modified in place)
        :param text_offset: 'advTextOffset' value
        """

    @abstractmethod
    async def get_all_sensors(
        self,
        float_dict: dict,
        switches_dict: dict,
        text_dict: dict,
        writable_dict: dict,
        pending_dict: dict,
    ):
        """Discover and enumerate all sensors.

        :param float_dict: Dictionary to fill with float sensors
        :param switches_dict: Dictionary to fill with switch sensors
        :param text_dict: Dictionary to fill with text sensors
        :param writable_dict: Dictionary to fill with writable sensors
        :param pending_dict: Dictionary to fill with pending sensors (v1.2 only)
        """
