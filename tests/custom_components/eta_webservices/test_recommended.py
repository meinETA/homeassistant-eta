"""Tests for the repair offering the recommended values that are not selected."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices.const import (
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_WRITABLE_SENSORS,
    DOMAIN,
    FLOAT_DICT,
    SWITCHES_DICT,
    WRITABLE_DICT,
)
from custom_components.eta_webservices.recommended import (
    ISSUE_PREFIX,
    async_apply,
    async_check_recommended,
    describe,
    missing_recommended,
)
from homeassistant.helpers import issue_registry as ir


def _ep(url: str, name: str) -> dict:
    return {"url": url, "friendly_name": name, "unit": "", "value": 0}


ROLE = "eta_x_264_10891_0_0_12018"  # boiler: ignition counter (a role)
ROLE2 = "eta_x_264_10891_0_0_12153"  # boiler: full-load hours (a role)
OTHER = "eta_x_264_10891_0_0_99999"  # no role
CONFIG = {
    FLOAT_DICT: {
        ROLE: _ep("/264/10891/0/0/12018", "Kessel > Zählerstände > Zähler Zündungen"),
        ROLE2: _ep("/264/10891/0/0/12153", "Kessel > Zählerstände > Volllaststunden"),
        OTHER: _ep("/264/10891/0/0/99999", "Kessel > Sonstiges > Irgendwas"),
    },
    WRITABLE_DICT: {},
    CHOSEN_FLOAT_SENSORS: [ROLE2],
    CHOSEN_WRITABLE_SENSORS: [],
}


def test_missing_recommended_only_unselected_roles() -> None:
    """Only values with a role that are not selected and not declined."""
    assert missing_recommended(CONFIG, set()) == {CHOSEN_FLOAT_SENSORS: [ROLE]}
    assert missing_recommended(CONFIG, {ROLE}) == {}


def test_describe_groups_by_device() -> None:
    """One count per terminal value, listed by device."""
    count, names = describe(CONFIG, {CHOSEN_FLOAT_SENSORS: [ROLE, ROLE2]})
    assert count == 2
    assert names == "- Kessel: 2"


async def test_repair_selects_or_remembers_declined(hass) -> None:
    """Selecting adds the values; declining clears the repair for good."""
    entry = MockConfigEntry(domain=DOMAIN, data=dict(CONFIG), title="Keller")
    entry.add_to_hass(hass)
    await async_check_recommended(hass, entry)
    issues = [
        i
        for (d, i) in ir.async_get(hass).issues
        if d == DOMAIN and i.startswith(ISSUE_PREFIX)
    ]
    assert len(issues) == 1

    await async_apply(hass, entry, True)
    assert set(entry.options[CHOSEN_FLOAT_SENSORS]) == {ROLE, ROLE2}

    entry2 = MockConfigEntry(domain=DOMAIN, data=dict(CONFIG), title="Zwei")
    entry2.add_to_hass(hass)
    await async_check_recommended(hass, entry2)
    await async_apply(hass, entry2, False)
    assert CHOSEN_FLOAT_SENSORS not in entry2.options
    remaining = [
        i
        for (d, i) in ir.async_get(hass).issues
        if d == DOMAIN and i.startswith(f"{ISSUE_PREFIX}{entry2.entry_id}")
    ]
    assert remaining == []


async def test_fix_flow_lists_values_and_selects(hass) -> None:
    """The repair dialog shows the count and devices; the tick selects them."""
    from custom_components.eta_webservices.repairs import RecommendedValuesFlow

    entry = MockConfigEntry(domain=DOMAIN, data=dict(CONFIG), title="Keller")
    entry.add_to_hass(hass)
    flow = RecommendedValuesFlow(entry.entry_id)
    flow.hass = hass
    result = await flow.async_step_init()
    assert result["type"] == "form"
    assert result["description_placeholders"] == {"count": "1", "list": "- Kessel: 1"}
    result = await flow.async_step_init({"select": True})
    assert result["type"] == "create_entry"
    assert set(entry.options[CHOSEN_FLOAT_SENSORS]) == {ROLE, ROLE2}


async def test_fix_flow_ignores_issue_data_on_open(hass) -> None:
    """HA opens the flow with the issue data: that is no answer of the form."""
    from custom_components.eta_webservices.repairs import RecommendedValuesFlow

    entry = MockConfigEntry(domain=DOMAIN, data=dict(CONFIG), title="Keller")
    entry.add_to_hass(hass)
    flow = RecommendedValuesFlow(entry.entry_id)
    flow.hass = hass
    result = await flow.async_step_init(
        {"entry_id": entry.entry_id, "kind": "recommended"}
    )
    assert result["type"] == "form"


def test_unused_charge_key_is_not_recommended() -> None:
    """The hot water key of a buffer without hot water zone is not offered."""
    buffer = "eta_x_264_10601_0_0_13025"
    zone = "eta_x_264_10601_0_0_12134"
    config = {
        SWITCHES_DICT: {
            buffer: {**_ep("/264/10601/0/0/13025", "Puffer > Sofort laden")},
            zone: {**_ep("/264/10601/0/0/12134", "Puffer > Warmwasser sofort laden")},
        },
    }
    assert missing_recommended(config, set()) == {CHOSEN_SWITCHES: [buffer]}
