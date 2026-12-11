"""Switch platform for the ETA sensor integration in Home Assistant."""

from __future__ import annotations

import logging
import time

from homeassistant import config_entries
from homeassistant.components.switch import ENTITY_ID_FORMAT, SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ETAEndpoint
from .const import CHOSEN_SWITCHES, DOMAIN, SENSOR_UPDATE_COORDINATOR, SWITCHES_DICT
from .coordinator import ETASensorUpdateCoordinator
from .entity import EtaEntity, has_value
from .utils.read_only import is_read_only

_LOGGER = logging.getLogger(__name__)

# After a write the terminal may still report the old state for a moment, and a
# poll that started before the write returns it. Such reads must not flip the
# switch back; once the poll agrees or this time has passed, the poll wins.
WRITE_HOLD_SECONDS = 15


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: config_entries.ConfigEntry,
    async_add_entities,
):
    """Setup switches from a config entry created in the integrations UI."""
    config = hass.data[DOMAIN][config_entry.entry_id]
    coordinator = config[SENSOR_UPDATE_COORDINATOR]

    chosen_entities = config[CHOSEN_SWITCHES]
    # In read-only mode all switches are binary sensors (binary_sensor.py)
    if is_read_only(config):
        chosen_entities = []
    # Create switch entities for all writable chosen entities
    # We set the default for is_writable to True to keep the old behaviour of showing all entities as switches
    switches = [
        EtaSwitch(config, hass, entity, config[SWITCHES_DICT][entity], coordinator)
        for entity in chosen_entities
        if config[SWITCHES_DICT][entity].get("is_writable", True)
    ]
    async_add_entities(switches, update_before_add=False)


class EtaSwitch(EtaEntity, SwitchEntity, CoordinatorEntity[ETASensorUpdateCoordinator]):
    """Representation of a Switch."""

    def __init__(  # noqa: D107
        self,
        config: dict,
        hass: HomeAssistant,
        unique_id: str,
        endpoint_info: ETAEndpoint,
        coordinator: ETASensorUpdateCoordinator,
    ) -> None:
        _LOGGER.debug("ETA Integration - init switch")

        EtaEntity.__init__(
            self, config, hass, unique_id, endpoint_info, ENTITY_ID_FORMAT
        )
        CoordinatorEntity.__init__(self, coordinator)  # pyright: ignore[reportArgumentType]

        self._attr_icon = "mdi:power"
        self._attr_entity_category = EntityCategory.CONFIG

        self.on_value = endpoint_info["valid_values"].get("on_value", 1803)  # pyright: ignore[reportOptionalMemberAccess]
        self.off_value = endpoint_info["valid_values"].get("off_value", 1802)  # pyright: ignore[reportOptionalMemberAccess]
        data = self.coordinator.data.get(self.uri)
        self._attr_is_on = bool(data) if data is not None else None
        # state written last and when (monotonic), until a poll confirms it
        self._written: tuple[bool, float] | None = None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Update attributes when the coordinator updates."""
        data = self.coordinator.data.get(self.uri)
        if self.coordinator.data:
            polled = bool(data) if data is not None else None
            if self._written is not None:
                wanted, written_at = self._written
                if (
                    polled == wanted
                    or time.monotonic() - written_at > WRITE_HOLD_SECONDS
                ):
                    self._written = None
                else:
                    polled = wanted  # read before the terminal applied the write
            self._attr_is_on = polled
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the last updates read a value (see ValueRounds)."""
        return super().available and has_value(self, self.coordinator)

    async def _async_write(self, on: bool) -> None:
        eta_client = self._create_eta_client()
        res = await eta_client.set_switch_state(
            self.uri, self.on_value if on else self.off_value
        )
        if res:
            self._written = (on, time.monotonic())
            self._attr_is_on = on
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs):
        """Turn the switch on."""
        await self._async_write(True)

    async def async_turn_off(self, **kwargs):
        """Turn the switch off."""
        await self._async_write(False)
