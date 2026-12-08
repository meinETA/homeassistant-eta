"""Low-level service support for ETA Sensors."""

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EtaAPI
from .const import (
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DOMAIN,
    MAX_PARALLEL_REQUESTS,
    REQUEST_SEMAPHORE,
)
from .utils.read_only import is_read_only

WRITE_ENDPOINT_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Required("endpoint_url"): cv.string,
        vol.Required("value"): cv.string,
        vol.Optional("begin"): vol.All(vol.Coerce(int), vol.Range(min=0, max=96)),
        vol.Optional("end"): vol.All(vol.Coerce(int), vol.Range(min=0, max=96)),
    },
)


def _resolve_entry(hass: HomeAssistant, entry_id: str | None) -> ConfigEntry:
    """Find the config entry a service call is meant for.

    Without an explicit id the call is only unambiguous if exactly one
    instance is loaded; guessing would write to the wrong ETA terminal.
    """
    loaded = hass.config_entries.async_loaded_entries(DOMAIN)
    if entry_id is not None:
        for entry in loaded:
            if entry.entry_id == entry_id:
                return entry
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="service_entry_not_found",
            translation_placeholders={"entry_id": entry_id},
        )
    if len(loaded) == 1:
        return loaded[0]
    if not loaded:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="service_no_entry_loaded"
        )
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="service_entry_required"
    )


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register the low-level services once for all config entries.

    The services are registered by async_setup, not per config entry: a second
    registration would replace the handler of the first instance. The target
    instance is resolved on every call instead.
    """

    async def handle_write(call: ServiceCall):
        """Handle the service call."""
        entry = _resolve_entry(hass, call.data.get("config_entry_id"))
        config = hass.data[DOMAIN][entry.entry_id]
        session = async_get_clientsession(hass)
        url = call.data.get("endpoint_url", "")
        value = call.data.get("value")
        begin = call.data.get("begin", None)
        end = call.data.get("end", None)
        eta_client = EtaAPI(
            session,
            config.get(CONF_HOST),
            config.get(CONF_PORT),
            max_concurrent_requests=config.get(
                MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS
            ),
            request_semaphore=config.get(REQUEST_SEMAPHORE),
            # raises the translated EtaReadOnlyError in read-only mode
            read_only=is_read_only(config),
        )
        success = await eta_client.write_endpoint(url, value, begin, end)
        if not success:
            raise HomeAssistantError("Could not write value, see log for details")

    hass.services.async_register(
        DOMAIN, "write_value", handle_write, schema=WRITE_ENDPOINT_SCHEMA
    )
