"""Tests for repair issues across the config entry lifecycle."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import eta_webservices
from custom_components.eta_webservices import recommended
from custom_components.eta_webservices.analytics import (
    ANALYTICS_DATA,
    EtaAnalyticsCoordinator,
)
from custom_components.eta_webservices.const import DOMAIN, FLOAT_DICT
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util


@pytest.fixture
def mock_eta_loader():
    """Resolve the actual integration callbacks without loading dependencies."""
    integration = Mock(
        domain=DOMAIN,
        version="test",
        async_get_component=AsyncMock(return_value=eta_webservices),
    )
    with patch(
        "homeassistant.loader.async_get_integration",
        AsyncMock(return_value=integration),
    ):
        yield integration


def _create_issue(hass, issue_id, *, domain=DOMAIN, persistent=False):
    ir.async_create_issue(
        hass,
        domain,
        issue_id,
        is_fixable=issue_id.startswith(
            ("delivery_", "legacy_mode_", "recommended_values_")
        ),
        is_persistent=persistent,
        severity=ir.IssueSeverity.WARNING,
        translation_key="test_issue",
    )


async def test_unload_preserves_issues_and_removal_cleans_them(hass, mock_eta_loader):
    """Only permanent removal deletes the entry's issues and analytics cache."""
    entry = MockConfigEntry(
        domain=DOMAIN, entry_id="plant", state=ConfigEntryState.LOADED
    )
    other = MockConfigEntry(domain=DOMAIN, entry_id="plant_second")
    entry.add_to_hass(hass)
    other.add_to_hass(hass)
    hass.data[DOMAIN] = {entry.entry_id: {}}
    other_coordinator = object()
    hass.data[ANALYTICS_DATA] = {
        entry.entry_id: object(),
        other.entry_id: other_coordinator,
    }
    removed_issues = {
        (DOMAIN, "legacy_mode_plant"),
        (DOMAIN, "legacy_scheme_plant"),
        (DOMAIN, "rename_reselect_plant"),
        (DOMAIN, "delivery_plant_abcdef01"),
        (DOMAIN, "delivery_plant_abcdef02"),
        (DOMAIN, "recommended_values_plant_abcdef01"),
        (DOMAIN, "recommended_values_plant_abcdef02"),
    }
    retained_issues = {
        (DOMAIN, "delivery_plant_second_abcdef01"),
        (DOMAIN, "recommended_values_plant_second_abcdef01"),
        (DOMAIN, "delivery_plant_unrecognized"),
        (DOMAIN, "unrelated_plant"),
        ("other_domain", "delivery_plant_abcdef01"),
    }
    for domain, issue_id in removed_issues | retained_issues:
        _create_issue(hass, issue_id, domain=domain)

    with patch.object(
        hass.config_entries, "async_unload_platforms", AsyncMock(return_value=True)
    ):
        assert await hass.config_entries.async_unload(entry.entry_id)
    registry = ir.async_get(hass)
    assert set(registry.issues) == removed_issues | retained_issues

    assert await hass.config_entries.async_remove(entry.entry_id) == {
        "require_restart": False
    }
    assert set(registry.issues) == retained_issues
    assert hass.data[ANALYTICS_DATA] == {other.entry_id: other_coordinator}


async def test_setup_cleans_orphaned_registry_records(hass, mock_eta_loader):
    """Startup removes persistent and inactive orphans and keeps disabled entries."""
    disabled = MockConfigEntry(domain=DOMAIN, disabled_by=ConfigEntryDisabler.USER)
    disabled.add_to_hass(hass)
    orphaned_delivery = "delivery_removed_abcdef01"
    orphaned_recommendation = "recommended_values_removed_abcdef02"
    disabled_issue = f"delivery_{disabled.entry_id}_abcdef03"
    _create_issue(hass, orphaned_delivery, persistent=True)
    _create_issue(hass, orphaned_recommendation)
    _create_issue(hass, disabled_issue, persistent=True)
    registry = ir.async_get(hass)
    recommendation_key = (DOMAIN, orphaned_recommendation)
    registry.issues[recommendation_key] = replace(
        registry.issues[recommendation_key], active=False, data=None, is_fixable=None
    )

    with (
        patch.object(
            eta_webservices,
            "async_get_integration",
            AsyncMock(return_value=mock_eta_loader),
        ),
        patch.object(eta_webservices, "async_setup_card"),
        patch.object(eta_webservices, "async_setup_entity_editor"),
        patch.object(eta_webservices, "async_setup_panels"),
        patch.object(eta_webservices, "async_ensure_fast_label"),
        patch.object(eta_webservices, "async_setup_services"),
    ):
        assert await eta_webservices.async_setup(hass, {})
    assert set(registry.issues) == {(DOMAIN, disabled_issue)}


async def test_rescan_cannot_recreate_delivery_issue(hass, mock_eta_loader):
    """A rescan can finish reading history after its entry has been removed."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    coordinator = EtaAnalyticsCoordinator(
        hass, {}, {"stock": "eta_stock"}, entry_id=entry.entry_id
    )
    hass.data[ANALYTICS_DATA] = {entry.entry_id: coordinator}

    async def remove_while_loading_history(*_args):
        await hass.config_entries.async_remove(entry.entry_id)
        now = dt_util.now()
        return [(now - timedelta(hours=1), 1000.0), (now, 3000.0)]

    with (
        patch.object(
            coordinator.history, "hourly", side_effect=remove_while_loading_history
        ),
        patch.object(coordinator, "async_refresh"),
    ):
        assert await coordinator.async_rescan() == 1

    assert not ir.async_get(hass).issues


async def test_recommendation_check_cannot_recreate_issue(hass, mock_eta_loader):
    """An entry can be removed while the recommendation check loads preferences."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            FLOAT_DICT: {
                "eta_x_264_10891_0_0_12018": {
                    "url": "/264/10891/0/0/12018",
                    "friendly_name": "Kessel > Zählerstände > Zähler Zündungen",
                }
            }
        },
    )
    entry.add_to_hass(hass)
    assert recommended.missing_recommended(entry.data, set())

    async def remove_while_loading_preferences(*_args):
        await hass.config_entries.async_remove(entry.entry_id)
        return set()

    with patch.object(
        recommended, "async_dismissed", side_effect=remove_while_loading_preferences
    ):
        await recommended.async_check_recommended(hass, entry)

    assert not ir.async_get(hass).issues
