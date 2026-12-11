"""Migration away from the deprecated legacy API mode (repair, backup, restore)."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices import async_remove_entry, async_setup_entry
from custom_components.eta_webservices.config_flow import EtaOptionsFlowHandler
from custom_components.eta_webservices.const import (
    BACKGROUND_DISCOVERY,
    DOMAIN,
    FORCE_LEGACY_MODE,
    MAX_PARALLEL_REQUESTS,
    OPTIONS_ACTION_DELETE_LEGACY_BACKUP,
    OPTIONS_ACTION_RESTORE_LEGACY_BACKUP,
    OPTIONS_UPDATE_ACTION,
    UPDATE_INTERVAL,
)
from custom_components.eta_webservices.repairs import (
    LegacyModeRepairFlow,
    async_create_fix_flow,
)
from custom_components.eta_webservices.utils.legacy_mode import (
    async_disable_legacy_mode,
    async_load_backup,
    async_restore_backup,
    async_sync_legacy_mode_issue,
    legacy_mode_issue_id,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

DATA = {CONF_HOST: "192.168.0.25", CONF_PORT: 8080, FORCE_LEGACY_MODE: True}
# the "API & polling settings" step copies the flag into the options
OPTIONS = {UPDATE_INTERVAL: 60, MAX_PARALLEL_REQUESTS: 3, FORCE_LEGACY_MODE: True}


def _entry(hass: HomeAssistant, data=None, options=None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        version=10,
        data=dict(DATA if data is None else data),
        options=dict(OPTIONS if options is None else options),
    )
    entry.add_to_hass(hass)
    return entry


def _issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, legacy_mode_issue_id(entry.entry_id)
    )


def _repair_flow(hass: HomeAssistant, entry_id: str) -> LegacyModeRepairFlow:
    flow = LegacyModeRepairFlow(entry_id)
    flow.hass = hass
    flow.handler = DOMAIN
    flow.flow_id = "repair_flow"
    return flow


def _options_flow(hass: HomeAssistant, entry: MockConfigEntry) -> EtaOptionsFlowHandler:
    flow = EtaOptionsFlowHandler()
    flow.hass = hass
    flow.handler = entry.entry_id
    flow.async_abort = Mock(side_effect=lambda reason: f"aborted:{reason}")
    flow.async_show_form = Mock(return_value="form")
    flow.async_create_entry = Mock(return_value="entry_result")
    return flow


# ---------------------------------------------------------------------------
# repair issue
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "options"),
    [
        (DATA, {}),
        ({**DATA, FORCE_LEGACY_MODE: False}, OPTIONS),
    ],
    ids=["in data", "only in options"],
)
async def test_issue_raised_while_flag_set(hass: HomeAssistant, data, options):
    """Setup checks the merged config, so a flag only in the options counts too."""
    entry = _entry(hass, data, options)

    async_sync_legacy_mode_issue(hass, entry, {**entry.data, **entry.options})

    issue = _issue(hass, entry)
    assert issue is not None
    assert issue.is_fixable
    assert issue.translation_key == "legacy_mode_deprecated"
    assert issue.data == {"entry_id": entry.entry_id}
    assert issue.translation_placeholders["title"] == "Boiler"


async def test_issue_cleared_without_flag(hass: HomeAssistant):
    """The repair (or a fresh entry) leaves no issue behind."""
    entry = _entry(hass)
    async_sync_legacy_mode_issue(hass, entry, DATA)

    async_sync_legacy_mode_issue(hass, entry, {FORCE_LEGACY_MODE: False})

    assert _issue(hass, entry) is None


async def test_setup_entry_syncs_issue():
    """async_setup_entry raises the issue from the merged config."""
    entry = Mock(
        entry_id="e1",
        data={**DATA, FORCE_LEGACY_MODE: False},
        options={FORCE_LEGACY_MODE: True},
    )
    with (
        patch(
            "custom_components.eta_webservices.async_sync_legacy_mode_issue",
            side_effect=RuntimeError("stop"),
        ) as sync,
        patch("custom_components.eta_webservices._apply_pending_rename"),
        patch("custom_components.eta_webservices._remove_stale_rename_duplicates"),
        patch("custom_components.eta_webservices._sync_migration_issue"),
        pytest.raises(RuntimeError, match="stop"),
    ):
        await async_setup_entry(Mock(data={}), entry)

    assert sync.call_args.args[2][FORCE_LEGACY_MODE] is True


# ---------------------------------------------------------------------------
# repair flow
# ---------------------------------------------------------------------------


async def test_fix_flow_created_for_entry(hass: HomeAssistant):
    """The issue data names the entry of the flow."""
    flow = await async_create_fix_flow(hass, "legacy_mode_e1", {"entry_id": "e1"})

    assert isinstance(flow, LegacyModeRepairFlow)
    assert flow._entry_id == "e1"


async def test_repair_shows_confirmation(hass: HomeAssistant):
    """The steps are explained before anything changes."""
    entry = _entry(hass)

    result = await _repair_flow(hass, entry.entry_id).async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "confirm"
    assert result["description_placeholders"]["title"] == "Boiler"
    assert entry.data[FORCE_LEGACY_MODE] is True
    assert await async_load_backup(hass, entry.entry_id) is None


async def test_repair_backs_up_and_unsets_flag(hass: HomeAssistant):
    """The backup holds data, options and version from before; the flag is off everywhere."""
    entry = _entry(hass)

    result = await _repair_flow(hass, entry.entry_id).async_step_confirm({})

    assert result["type"] == "create_entry"
    backup = await async_load_backup(hass, entry.entry_id)
    assert backup["data"] == DATA
    assert backup["options"] == OPTIONS
    assert backup["version"] == 10
    assert backup["created_at"]
    assert entry.data == {**DATA, FORCE_LEGACY_MODE: False}
    assert entry.options == {**OPTIONS, FORCE_LEGACY_MODE: False}


async def test_repair_keeps_options_without_flag(hass: HomeAssistant):
    """The flag is not added to options that never had it."""
    entry = _entry(hass, options={UPDATE_INTERVAL: 60})

    await async_disable_legacy_mode(hass, entry)

    assert entry.options == {UPDATE_INTERVAL: 60}
    assert entry.data[FORCE_LEGACY_MODE] is False


async def test_repair_aborts_for_unknown_entry(hass: HomeAssistant):
    """The entry was deleted while the repair dialog was open."""
    result = await _repair_flow(hass, "gone").async_step_confirm({})

    assert result["type"] == "abort"
    assert result["reason"] == "entry_not_found"


@pytest.mark.parametrize("initial", [True, False])
async def test_repair_aborts_while_discovering(hass: HomeAssistant, initial):
    """The reload would cancel a running (re)discovery."""
    entry = _entry(hass, data={**DATA, BACKGROUND_DISCOVERY: initial})

    with patch(
        "custom_components.eta_webservices.utils.legacy_mode.rediscovery_running",
        return_value=not initial,
    ):
        result = await _repair_flow(hass, entry.entry_id).async_step_confirm({})

    assert result["reason"] == "discovery_running"
    assert entry.data[FORCE_LEGACY_MODE] is True
    assert await async_load_backup(hass, entry.entry_id) is None


# ---------------------------------------------------------------------------
# restore / delete
# ---------------------------------------------------------------------------


async def test_restore_puts_back_config_and_version(hass: HomeAssistant):
    """Restoring undoes the repair and later changes, and consumes the backup."""
    entry = _entry(hass)
    await async_disable_legacy_mode(hass, entry)
    # e.g. a rediscovery and a later schema migration
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "FLOAT_DICT": {}}, options={}, version=11
    )

    options = await async_restore_backup(hass, entry)

    assert options == OPTIONS
    assert entry.data == DATA
    assert entry.options == OPTIONS
    assert entry.version == 10
    assert await async_load_backup(hass, entry.entry_id) is None


async def test_restore_without_backup(hass: HomeAssistant):
    """Nothing changes without a backup."""
    entry = _entry(hass)

    assert await async_restore_backup(hass, entry) is None
    assert entry.data == DATA


async def test_options_offer_backup_actions_only_with_backup(hass: HomeAssistant):
    """Restore and delete are hidden until the repair has made a backup."""
    entry = _entry(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {**DATA}
    flow = _options_flow(hass, entry)

    def actions():
        schema = flow.async_show_form.call_args.kwargs["data_schema"].schema
        return schema[next(iter(schema))].config["options"]

    await flow.async_step_init()
    assert OPTIONS_ACTION_RESTORE_LEGACY_BACKUP not in actions()
    assert OPTIONS_ACTION_DELETE_LEGACY_BACKUP not in actions()

    await async_disable_legacy_mode(hass, entry)
    await flow.async_step_init()
    assert actions()[-2:] == [
        OPTIONS_ACTION_RESTORE_LEGACY_BACKUP,
        OPTIONS_ACTION_DELETE_LEGACY_BACKUP,
    ]


@pytest.mark.parametrize(
    ("action", "step"),
    [
        (OPTIONS_ACTION_RESTORE_LEGACY_BACKUP, "async_step_restore_legacy_backup"),
        (OPTIONS_ACTION_DELETE_LEGACY_BACKUP, "async_step_delete_legacy_backup"),
    ],
)
async def test_options_route_backup_actions(hass: HomeAssistant, action, step):
    """Both actions lead to their step."""
    entry = _entry(hass)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {**DATA}
    flow = _options_flow(hass, entry)

    with patch.object(EtaOptionsFlowHandler, step, return_value="next") as target:
        result = await flow.async_step_init({OPTIONS_UPDATE_ACTION: action})

    assert result == "next"
    target.assert_awaited_once()


async def test_options_restore(hass: HomeAssistant):
    """The confirmed restore keeps the restored options as the flow result."""
    entry = _entry(hass)
    await async_disable_legacy_mode(hass, entry)
    flow = _options_flow(hass, entry)

    assert await flow.async_step_restore_legacy_backup() == "form"
    assert entry.data[FORCE_LEGACY_MODE] is False

    assert await flow.async_step_restore_legacy_backup({}) == "entry_result"
    assert flow.async_create_entry.call_args.kwargs["data"] == OPTIONS
    assert entry.data == DATA
    assert await async_load_backup(hass, entry.entry_id) is None


async def test_options_restore_aborts_while_discovering(hass: HomeAssistant):
    """Restoring would reload the entry and cancel a running rediscovery."""
    entry = _entry(hass)
    await async_disable_legacy_mode(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {**entry.data}
    flow = _options_flow(hass, entry)

    with patch(
        "custom_components.eta_webservices.config_flow.rediscovery_running",
        return_value=True,
    ):
        result = await flow.async_step_restore_legacy_backup({})

    assert result == "aborted:discovery_running"
    assert entry.data[FORCE_LEGACY_MODE] is False


async def test_options_delete(hass: HomeAssistant):
    """Deleting the backup leaves the options unchanged (no reload)."""
    entry = _entry(hass)
    await async_disable_legacy_mode(hass, entry)
    options = dict(entry.options)
    flow = _options_flow(hass, entry)

    assert await flow.async_step_delete_legacy_backup() == "form"
    assert await flow.async_step_delete_legacy_backup({}) == "entry_result"

    assert flow.async_create_entry.call_args.kwargs["data"] == options
    assert await async_load_backup(hass, entry.entry_id) is None


@pytest.mark.parametrize(
    "step", ["async_step_restore_legacy_backup", "async_step_delete_legacy_backup"]
)
async def test_options_abort_without_backup(hass: HomeAssistant, step):
    """The backup was deleted meanwhile, e.g. in another options dialog."""
    entry = _entry(hass)
    flow = _options_flow(hass, entry)

    assert await getattr(flow, step)({}) == "aborted:backup_not_found"


# ---------------------------------------------------------------------------
# entry removal
# ---------------------------------------------------------------------------


async def test_remove_entry_forgets_backup_and_issue(hass: HomeAssistant):
    """Neither the backup nor the issue outlive their entry."""
    entry = _entry(hass)
    async_sync_legacy_mode_issue(hass, entry, DATA)
    await async_disable_legacy_mode(hass, entry)

    with (
        patch("custom_components.eta_webservices.async_remove_panel"),
        patch("custom_components.eta_webservices.async_forget_entry"),
        patch("custom_components.eta_webservices.async_remove_raw_data", AsyncMock()),
        patch("custom_components.eta_webservices.async_remove_menu_tree", AsyncMock()),
        patch(
            "custom_components.eta_webservices.async_remove_upload_info", AsyncMock()
        ),
    ):
        await async_remove_entry(hass, entry)

    assert await async_load_backup(hass, entry.entry_id) is None
    assert _issue(hass, entry) is None
