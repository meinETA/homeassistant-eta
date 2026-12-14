"""Select entities: the wood type of a log wood boiler (analytics, "Auswertung").

The wood type turns the heat of a log wood boiler into stacked cubic metres
(rm) of wood; it is kept over restarts and read by the analytics coordinator.
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .analytics.const import (
    ANALYTICS,
    ANALYTICS_DATA,
    DEVICE_NAMES,
    WOOD_DEFAULT,
    WOOD_KWH_PER_RM,
    WOOD_TYPE_DATA,
)
from .analytics.sources import is_log_wood, terminal_language
from .const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    DOMAIN,
    FLOAT_DICT,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
)
from .utils import create_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the wood type for a log wood boiler."""
    config = hass.data[DOMAIN][config_entry.entry_id]
    stable = config.get(STABLE_ID) or str(config.get(CONF_HOST, "")).replace(".", "_")
    chosen = [
        *(config.get(CHOSEN_FLOAT_SENSORS) or []),
        *(config.get(CHOSEN_TEXT_SENSORS) or []),
        *(config.get(CHOSEN_WRITABLE_SENSORS) or []),
    ]
    if is_log_wood(chosen, stable):
        async_add_entities([EtaWoodTypeSelect(config, config_entry.entry_id, stable)])


class EtaWoodTypeSelect(SelectEntity, RestoreEntity):
    """Wood type of a log wood boiler (hardwood, softwood, mixed)."""

    _attr_has_entity_name = True
    _attr_translation_key = "analytics_wood_type"
    _attr_options = list(WOOD_KWH_PER_RM)

    def __init__(self, config: dict, entry_id: str, stable: str) -> None:
        """Create the select on the "Auswertung" device."""
        self._entry_id = entry_id
        self._attr_unique_id = f"eta_{stable}_{ANALYTICS}_wood_type"
        self._attr_current_option = WOOD_DEFAULT
        names = [
            info.get("friendly_name", "")
            for key in (FLOAT_DICT, TEXT_DICT, SWITCHES_DICT)
            for info in (config.get(key) or {}).values()
        ]
        self._attr_device_info = create_device_info(
            config.get(CONF_HOST, ""),
            config.get(CONF_PORT, ""),
            DEVICE_NAMES["de"],
            config.get(CONF_NAME),
            display_name=DEVICE_NAMES[terminal_language(names)],
        )

    async def async_added_to_hass(self) -> None:
        """Take the last chosen wood type."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in WOOD_KWH_PER_RM:
            self._attr_current_option = last.state
        self.hass.data.setdefault(WOOD_TYPE_DATA, {})[self._entry_id] = (
            self._attr_current_option
        )

    async def async_select_option(self, option: str) -> None:
        """Change the wood type; the analytics recompute the wood in rm."""
        self._attr_current_option = option
        self.hass.data.setdefault(WOOD_TYPE_DATA, {})[self._entry_id] = option
        self.async_write_ha_state()
        coordinator = self.hass.data.get(ANALYTICS_DATA, {}).get(self._entry_id)
        if coordinator is not None:
            await coordinator.async_request_refresh()
