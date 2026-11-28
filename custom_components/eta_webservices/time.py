"""Time platform for the ETA sensor integration in Home Assistant."""

from __future__ import annotations

from datetime import time
import logging

from homeassistant import config_entries
from homeassistant.components.time import ENTITY_ID_FORMAT, TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .api import ETAEndpoint, ETAValidWritableValues
from .const import (
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    DOMAIN,
    WRITABLE_DICT,
    WRITABLE_UPDATE_COORDINATOR,
)
from .coordinator import ETAWritableUpdateCoordinator
from .entity import EtaCoordinatedSensorEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: config_entries.ConfigEntry,
    async_add_entities,
):
    """Setup time sensors from a config entry created in the integrations UI."""
    config = hass.data[DOMAIN][config_entry.entry_id]

    coordinator = config[WRITABLE_UPDATE_COORDINATOR]

    chosen_entities = config[CHOSEN_WRITABLE_SENSORS]
    time_sensors = [
        EtaTime(config, hass, entity, config[WRITABLE_DICT][entity], coordinator)
        for entity in chosen_entities
        if config[WRITABLE_DICT][entity]["unit"] == CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT
    ]
    async_add_entities(time_sensors, update_before_add=True)


class EtaTime(TimeEntity, EtaCoordinatedSensorEntity[str]):
    """Representation of a Time Sensor."""

    def __init__(  # noqa: D107
        self,
        config: dict,
        hass: HomeAssistant,
        unique_id: str,
        endpoint_info: ETAEndpoint,
        coordinator: ETAWritableUpdateCoordinator,
    ) -> None:
        _LOGGER.debug("ETA Integration - init time sensor")

        super().__init__(
            coordinator, config, hass, unique_id, endpoint_info, ENTITY_ID_FORMAT
        )

        self.valid_values: ETAValidWritableValues = endpoint_info["valid_values"]

        self._attr_entity_category = EntityCategory.CONFIG

        # set an initial value to avoid errors. This will be overwritten by the coordinator immediately after initialization.
        self._attr_native_value = time(hour=19)

    def handle_data_updates(self, data: str | None) -> None:
        """Calculate the actual time from its string representation (`HH:MM`) and set the entity's value."""
        if data is None:
            _LOGGER.info(
                "Sensor %s received None value; setting state to unavailable",
                self.entity_id,
            )
            self._attr_native_value = None
            return
        try:
            parsed_time = time.fromisoformat(data)
        except ValueError:
            _LOGGER.warning(
                "Sensor %s received invalid time value %r; setting state to unavailable",
                self.entity_id,
                data,
            )
            self._attr_native_value = None
            return
        self._attr_native_value = parsed_time

    async def async_set_value(self, value: time):
        """Calculate the minutes since midnight and write the value to the endpoint."""
        total_minutes = value.hour * 60 + value.minute
        if (
            total_minutes < self.valid_values["scaled_min_value"]
            or total_minutes > self.valid_values["scaled_max_value"]
        ):
            min_time = "{:02d}:{:02d}".format(
                *divmod(int(self.valid_values["scaled_min_value"]), 60)
            )
            max_time = "{:02d}:{:02d}".format(
                *divmod(int(self.valid_values["scaled_max_value"]), 60)
            )
            raise HomeAssistantError(
                f"Invalid time: Must be between {min_time} and {max_time}"
            )

        raw_value = round(total_minutes, self.valid_values["dec_places"])
        raw_value *= self.valid_values["scale_factor"]
        raw_value = round(raw_value, 0)

        eta_client = self._create_eta_client()
        success = await eta_client.write_endpoint(self.uri, raw_value)
        if not success:
            raise HomeAssistantError("Could not write value, see log for details")
        await self.coordinator.async_refresh()
