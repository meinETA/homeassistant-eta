"""Tests for stored deliveries and the repair asking for the price."""

from datetime import date

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices.analytics.delivery_store import (
    DeliveryStore,
    issue_id,
)
from custom_components.eta_webservices.const import DOMAIN
from homeassistant.helpers import issue_registry as ir

TODAY = date(2026, 12, 12)


@pytest.fixture
def entry_id(hass) -> str:
    """Register the entry that owns the deliveries."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    return entry.entry_id


async def test_recent_detected_delivery_asks_for_price(hass, entry_id) -> None:
    """A new jump within 60 days becomes a repair; an old one is only stored."""
    store = DeliveryStore(hass, entry_id)
    await store.async_load()
    await store.async_add_detected(
        [(date(2026, 12, 1), 3800.0), (date(2025, 9, 5), 3939.0)], TODAY
    )
    recent, old = sorted(store.items, key=lambda d: d.day, reverse=True)
    reg = ir.async_get(hass)
    assert reg.async_get_issue(DOMAIN, issue_id(entry_id, recent.id)) is not None
    assert reg.async_get_issue(DOMAIN, issue_id(entry_id, old.id)) is None
    assert recent.source == "detected" and recent.price is None


async def test_price_closes_the_repair_and_is_stored(hass, entry_id) -> None:
    """Entering the price removes the repair; the store keeps it."""
    store = DeliveryStore(hass, entry_id)
    await store.async_load()
    await store.async_add_detected([(date(2026, 12, 1), 3800.0)], TODAY)
    delivery = store.items[0]
    await store.async_set(delivery.id, delivery.day, 3850.0, 1250.0)
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, issue_id(entry_id, delivery.id)) is None
    again = DeliveryStore(hass, entry_id)
    await again.async_load()
    assert again.items[0].price == 1250.0 and again.items[0].kg == 3850.0


async def test_dismissed_jump_stays_ignored(hass, entry_id) -> None:
    """No delivery: a detected jump is kept as ignored, a manual one removed."""
    store = DeliveryStore(hass, entry_id)
    await store.async_load()
    await store.async_add_detected([(date(2026, 12, 1), 3800.0)], TODAY)
    detected = store.items[0]
    manual = await store.async_set(None, "2026-10-01", 1000.0, 300.0)
    await store.async_dismiss(detected.id)
    await store.async_dismiss(manual.id)
    assert [d.source for d in store.items] == ["ignored"]
    assert store.active == []


async def test_delivery_keeps_unit_as_entered(hass, entry_id) -> None:
    """40 srm of wood chips are stored as kg and keep the entered srm."""
    store = DeliveryStore(hass, entry_id)
    await store.async_load()
    await store.async_set(None, "2026-10-01", 10000.0, 1120.0, unit="srm", amount=40.0)
    again = DeliveryStore(hass, entry_id)
    await again.async_load()
    d = again.items[0]
    assert (d.kg, d.unit, d.amount, d.price_per_kg) == (10000.0, "srm", 40.0, 0.112)
