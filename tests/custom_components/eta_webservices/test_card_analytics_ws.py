"""Websocket commands of the analytics tab: save and delete deliveries."""

from unittest.mock import AsyncMock, MagicMock

from custom_components.eta_webservices.analytics import ANALYTICS_DATA
from custom_components.eta_webservices.analytics.delivery_store import DeliveryStore
from custom_components.eta_webservices.plant_card import card
from homeassistant.components import websocket_api
from homeassistant.setup import async_setup_component


async def _client(hass, hass_ws_client):
    assert await async_setup_component(hass, "websocket_api", {})
    for command in (card.ws_analytics, card.ws_delivery_save, card.ws_delivery_delete):
        websocket_api.async_register_command(hass, command)
    store = DeliveryStore(hass, "e1")
    coordinator = MagicMock(deliveries=store, async_refresh=AsyncMock())
    coordinator.view = lambda: {"deliveries": [d.as_dict() for d in store.items]}
    hass.data[ANALYTICS_DATA] = {"e1": coordinator}
    return await hass_ws_client(hass), store


async def test_save_and_delete_delivery(hass, hass_ws_client) -> None:
    """A delivery is added, gets a price and is removed again."""
    client, store = await _client(hass, hass_ws_client)
    await client.send_json_auto_id(
        {
            "type": "eta_webservices/delivery/save",
            "entry_id": "e1",
            "day": "2025-09-05",
            "kg": 3939,
        }
    )
    result = await client.receive_json()
    assert result["success"], result
    delivery_id = store.items[0].id
    await client.send_json_auto_id(
        {
            "type": "eta_webservices/delivery/save",
            "entry_id": "e1",
            "delivery_id": delivery_id,
            "day": "2025-09-05",
            "kg": 3939,
            "price": 1300.5,
        }
    )
    result = await client.receive_json()
    assert result["success"], result
    assert result["result"]["deliveries"][0]["price"] == 1300.5
    await client.send_json_auto_id(
        {
            "type": "eta_webservices/delivery/delete",
            "entry_id": "e1",
            "delivery_id": delivery_id,
        }
    )
    result = await client.receive_json()
    assert result["success"], result
    assert store.items == []
