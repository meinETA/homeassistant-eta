"""Adds config flow for ETA Sensors."""

import asyncio
import ipaddress
import logging
import re
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.util import dt as dt_util, slugify

from .api import EtaAPI
from .const import (
    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
    BACKGROUND_DISCOVERY,
    CARD_STATISTICS,
    CHOSEN_FLOAT_SENSORS,
    CHOSEN_PENDING_SENSORS,
    CHOSEN_SWITCHES,
    CHOSEN_TEXT_SENSORS,
    CHOSEN_WRITABLE_SENSORS,
    CUSTOM_UNITS,
    DEFAULT_MAX_PARALLEL_REQUESTS,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    ENABLE_DEBUG_LOGGING,
    FLOAT_DICT,
    FORCE_LEGACY_MODE,
    INSTANCE_UUID,
    INVISIBLE_UNITS,
    MAX_PARALLEL_REQUESTS,
    OPTIONS_ACTION_DECIMAL_PLACES,
    OPTIONS_ACTION_DELETE_LEGACY_BACKUP,
    OPTIONS_ACTION_PARALLEL_ONLY,
    OPTIONS_ACTION_PLANT_DATA,
    OPTIONS_ACTION_RENAME_ENTITIES,
    OPTIONS_ACTION_RESTORE_LEGACY_BACKUP,
    OPTIONS_ACTION_SIDEBAR,
    OPTIONS_UPDATE_ACTION,
    PENDING_DICT,
    PRESET,
    PRESET_RECOMMENDED,
    PRESETS,
    READ_ONLY,
    RENAME_PENDING_FROM,
    SIDEBAR_EDITOR,
    SIDEBAR_PANEL,
    STABLE_ID,
    SWITCHES_DICT,
    TEXT_DICT,
    UPDATE_INTERVAL,
    WRITABLE_DICT,
)
from .entity_editor.rediscovery import rediscovery_running
from .migration_restore import (
    MIGRATION_GUIDE_URL,
    RESTORE_SNAPSHOT_ID,
    async_find_snapshot,
)
from .panel import (
    async_set_sidebar,
    card_statistics_enabled,
    editor_sidebar_enabled,
    sidebar_enabled,
)
from .upload import async_get_upload_info
from .utils.legacy_mode import (
    ISSUES_URL as LEGACY_MODE_ISSUES_URL,
    async_load_backup as async_load_legacy_mode_backup,
    async_remove_backup as async_remove_legacy_mode_backup,
    async_restore_backup as async_restore_legacy_mode_backup,
)
from .utils.raw_data import async_get_raw_data_collected_at
from .utils.read_only import is_read_only

_LOGGER = logging.getLogger(__name__)
_HOSTNAME_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def _is_invalid_host_input(host: str) -> bool:
    """Return True if host input is malformed or unusable for ETA requests."""
    normalized_host = host.strip()
    if not normalized_host:
        return True

    # Users should only enter host/IP, never full URLs or paths.
    # This also prevents port forwarding via DDNS servies,
    # but leaving the ETA terminal accessible from the internet is a terrible idea anyway.
    if "/" in normalized_host:
        return True

    # Bracketed form is only valid for IPv6 literals like [2001:db8::1].
    if normalized_host.startswith("[") or normalized_host.endswith("]"):
        if not (normalized_host.startswith("[") and normalized_host.endswith("]")):
            return True
        inner_host = normalized_host[1:-1]
        try:
            parsed_ip = ipaddress.ip_address(inner_host)
        except ValueError:
            return True
        return parsed_ip.version != 6 or parsed_ip.is_unspecified

    # Unbracketed colon hosts are malformed for host:port URI construction.
    if ":" in normalized_host:
        return True

    # Accept valid IPv4 directly.
    try:
        return ipaddress.ip_address(normalized_host).is_unspecified
    except ValueError:
        pass

    # Otherwise require a valid hostname (RFC-like labels).
    if len(normalized_host) > 253:
        return True
    labels = normalized_host.rstrip(".").split(".")
    if not labels:
        return True
    if any(not label for label in labels):
        return True
    if any(_HOSTNAME_LABEL_RE.match(label) is None for label in labels):
        return True

    return False


def _entry_stable_id(entry: ConfigEntry) -> str:
    """Return the stored stable ID or the legacy host-based ID."""
    return str(
        entry.data.get(STABLE_ID)
        or str(entry.data.get(CONF_HOST, "")).replace(".", "_")
    )


class EtaFlowHandler(ConfigFlow, domain=DOMAIN):
    """Config flow for Eta."""

    VERSION = 10
    _restore_candidate: tuple[str, dict[str, Any]] | None = None
    _restore_offered = False

    def __init__(self) -> None:
        """Initialize."""
        self._errors = {}
        self.data = {}
        self._old_logging_level = logging.NOTSET
        self._endpoint_discovery_task: asyncio.Task | None = None
        self._endpoint_discovery_error: str | None = None
        self._pending_user_error: str | None = None
        # set by the connection check: the terminal only offers the API before v1.2
        self._legacy_api_version = False

    def _on_discovery_progress(self, message: str, progress: float | None) -> None:
        """Forward discovery progress updates to HA's progress tracking."""
        _LOGGER.debug("Discovery progress: %s", message)
        if progress is not None:
            self.async_update_progress(progress)

    async def async_step_user(self, user_input=None):
        """Handle a flow initialized by the user."""
        if user_input is None and not self._restore_offered:
            self._restore_offered = True
            self._restore_candidate = await async_find_snapshot(
                self.hass, self._async_current_entries(), self.VERSION
            )
            if self._restore_candidate is not None:
                return await self.async_step_restore_choice()

        self._errors = {}
        if self._pending_user_error is not None:
            self._errors["base"] = self._pending_user_error
            self._pending_user_error = None

        # Uncomment the next 2 lines if only a single instance of the integration is allowed:
        # if self._async_current_entries():
        #     return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            user_input[CONF_HOST] = str(user_input[CONF_HOST]).strip()
            if _is_invalid_host_input(user_input[CONF_HOST]):
                self._errors["base"] = "unknown_host"
                return await self._show_config_form_user(user_input)

            name_slug = slugify(user_input[CONF_NAME])
            stable_id = user_input.get(STABLE_ID, name_slug)
            for entry in self._async_current_entries():
                if (
                    entry.data.get(CONF_HOST, "") == user_input[CONF_HOST]
                    or slugify(entry.data.get(CONF_NAME)) == name_slug
                    or _entry_stable_id(entry) == stable_id
                ):
                    return self.async_abort(reason="single_instance_allowed")
            if user_input[ENABLE_DEBUG_LOGGING] and _LOGGER.parent is not None:
                self._old_logging_level = _LOGGER.parent.getEffectiveLevel()
                _LOGGER.parent.setLevel(logging.DEBUG)

            self.data = user_input
            # the legacy mode is no longer offered in the form, but stays in the data
            self.data[FORCE_LEGACY_MODE] = False
            # Name = frozen identity (konzept-v2): unique_id = eta_<slug(name)>_<uri>.
            self.data[STABLE_ID] = stable_id
            self._endpoint_discovery_error = None
            self._endpoint_discovery_task = self.hass.async_create_task(
                self._async_check_connection(
                    user_input[CONF_HOST], user_input[CONF_PORT]
                )
            )
            # Always show the progress first, even if the check is already done:
            # HA passes this step's user_input on to every step that follows a
            # "progress done" within the same call.
            return self.async_show_progress(
                step_id="check_connection",
                progress_action="check_connection",
                progress_task=self._endpoint_discovery_task,
            )

        user_input = {}
        # Keep previously entered values when coming back from the progress screen.
        user_input[CONF_NAME] = self.data.get(CONF_NAME)
        user_input[CONF_HOST] = self.data.get(CONF_HOST, "0.0.0.0")
        user_input[CONF_PORT] = self.data.get(CONF_PORT, "8080")

        return await self._show_config_form_user(user_input)

    async def async_step_restore_choice(self, user_input=None):
        """Offer to restore the setup of the previous repository."""
        return self.async_show_menu(
            step_id="restore_choice",
            menu_options=["restore", "manual"],
            description_placeholders={"guide_url": MIGRATION_GUIDE_URL},
        )

    async def async_step_manual(self, user_input=None):
        """Continue with a regular setup although a snapshot exists."""
        return await self.async_step_user()

    async def async_step_restore(self, user_input=None):
        """Create the entry in its old version, the migration restores the rest."""
        snapshot_id, snapshot = self._restore_candidate
        result = self.async_create_entry(
            title=snapshot["title"],
            data={**snapshot["data"], RESTORE_SNAPSHOT_ID: snapshot_id},
        )
        result["version"] = snapshot["version"]
        result["minor_version"] = snapshot["minor_version"]
        return result

    @callback
    def async_remove(self) -> None:
        """Clean up resources if the config flow is aborted/removed."""
        if (
            self._endpoint_discovery_task is not None
            and not self._endpoint_discovery_task.done()
        ):
            self._endpoint_discovery_task.cancel()
        self._restore_logging_level()

    async def async_step_check_connection(self, user_input=None):
        """Show a progress step while the connection to the terminal is checked."""
        if self._endpoint_discovery_task is None:
            return await self.async_step_user(self.data)

        if not self._endpoint_discovery_task.done():
            return self.async_show_progress(
                step_id="check_connection",
                progress_action="check_connection",
                progress_task=self._endpoint_discovery_task,
            )

        if self._endpoint_discovery_error is not None:
            self._restore_logging_level()
            self._pending_user_error = self._endpoint_discovery_error
            self._endpoint_discovery_task = None
            self._endpoint_discovery_error = None
            return self.async_show_progress_done(next_step_id="user")

        self._endpoint_discovery_task = None
        return self.async_show_progress_done(next_step_id="entities")

    async def async_step_entities(self, user_input=None):
        """Choose read-only mode and the preset, then create the entry.

        The endpoints are discovered after the setup in the background
        (discovery.py), which selects the entities of the preset. The entity
        editor in the sidebar panel changes the selection later.
        """
        # only this step's own form counts as a submission
        if user_input is not None and PRESET in user_input:
            self._restore_logging_level()
            self.data.setdefault(MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS)
            self.data.setdefault(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
            self.data[BACKGROUND_DISCOVERY] = True
            self.data[PRESET] = user_input[PRESET]
            # setup merges data and options; the entity editor writes the
            # options later, which then win
            self.data[READ_ONLY] = bool(user_input[READ_ONLY])
            return self.async_create_entry(
                title=self.data.get(CONF_NAME) or f"ETA at {self.data[CONF_HOST]}",
                data=self.data,
            )

        return self.async_show_form(
            step_id="entities",
            data_schema=vol.Schema(
                {
                    vol.Required(PRESET, default=PRESET_RECOMMENDED): (
                        selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=list(PRESETS),
                                mode=selector.SelectSelectorMode.DROPDOWN,
                                translation_key=PRESET,
                            )
                        )
                    ),
                    vol.Required(READ_ONLY, default=False): cv.boolean,
                }
            ),
            # the background discovery uses the legacy mode for APIs before v1.2
            errors=(
                {"base": "legacy_mode_selected"} if self._legacy_api_version else {}
            ),
        )

    async def _async_check_connection(self, host: str, port: str) -> None:
        """Check that the host answers like an ETA terminal (progress task)."""
        self._on_discovery_progress("Testing ETA endpoint", 0.01)
        try:
            try:
                # Wait a bit to make sure the UI has finished the transition to the progress view before we do the connectivity test.
                # This should fix a race condition with the UI where the test finishes
                # before the progress dialog is fully shown, causing the progress stop signal to get lost
                # and the progress dialog to get stuck on a spinner indefinitely
                await asyncio.sleep(0.5)
                valid = await asyncio.wait_for(self._test_url(host, port), timeout=20)
            except TimeoutError:
                _LOGGER.warning("ETA endpoint connectivity check timed out after 20s")
                self._endpoint_discovery_error = "unknown_host"
                return
            except Exception:
                _LOGGER.exception("Unexpected error while validating ETA endpoint")
                self._endpoint_discovery_error = "unknown_host"
                return

            if valid != 1:
                self._endpoint_discovery_error = (
                    "no_eta_endpoint" if valid == 0 else "unknown_host"
                )
                return

            # Endpoints are discovered after setup (see discovery.py).
            self._on_discovery_progress("Connection successful", 1.0)
        except asyncio.CancelledError:
            self._endpoint_discovery_error = None
            raise
        finally:
            if self._endpoint_discovery_error is not None:
                self._restore_logging_level()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):  # noqa: D102
        return EtaOptionsFlowHandler()

    async def _show_config_form_user(self, user_input):  # pylint: disable=unused-argument
        """Show the configuration form to edit host and port data."""
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME, default=user_input.get(CONF_NAME, "")
                    ): vol.All(str, vol.Length(min=1)),
                    vol.Required(CONF_HOST, default=user_input[CONF_HOST]): str,
                    vol.Required(CONF_PORT, default=user_input[CONF_PORT]): vol.All(
                        vol.Coerce(int), vol.Range(min=1, max=65535)
                    ),
                    vol.Required(ENABLE_DEBUG_LOGGING, default=False): cv.boolean,
                }
            ),
            errors=self._errors,
        )

    def _restore_logging_level(self) -> None:
        """Restore the previous root logger level if it was changed."""
        if self._old_logging_level != logging.NOTSET and _LOGGER.parent is not None:
            _LOGGER.parent.setLevel(self._old_logging_level)
            self._old_logging_level = logging.NOTSET

    async def _test_url(self, host, port):
        """Check host and port: 1 = ETA terminal, 0 = no ETA API, -1 = unreachable.

        Also remembers whether the terminal only offers the API before v1.2
        (legacy mode), which the next step warns about.
        """
        session = async_get_clientsession(self.hass)
        eta_client = EtaAPI(session, host, port)

        try:
            correct_version = await eta_client.is_correct_api_version()
        except (aiohttp.ClientError, OSError):
            _LOGGER.debug(
                "ETA terminal at %s:%s not reachable", host, port, exc_info=True
            )
            return -1
        except Exception:
            # an answer, but not the API version of an ETA terminal
            _LOGGER.debug("No ETA API at %s:%s", host, port, exc_info=True)
            return 0
        self._legacy_api_version = not correct_version
        return 1


def _local_time(timestamp: str | None) -> str | None:
    """Return an ISO timestamp as local time of the instance, None if invalid.

    Timestamps without a time zone are UTC.
    """
    parsed = dt_util.parse_datetime(timestamp) if isinstance(timestamp, str) else None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.UTC)
    return dt_util.as_local(parsed).strftime("%Y-%m-%d %H:%M")


def _decimal_place_candidates(config: dict) -> list[str]:
    """Return the chosen writable values the decimal-places option applies to.

    Values with a custom unit (e.g. times) have no decimal places. Read-only
    mode clears the chosen writable values on setup, so there are none then.
    """
    writable = config.get(WRITABLE_DICT)
    if not isinstance(writable, dict):
        return []
    return [
        uid
        for uid in config.get(CHOSEN_WRITABLE_SENSORS) or []
        if isinstance(writable.get(uid), dict)
        and writable[uid].get("unit") not in CUSTOM_UNITS
    ]


class EtaOptionsFlowHandler(OptionsFlow):
    """Options of an entry.

    The entities are chosen, and the terminal is searched again, in the entity
    editor of the sidebar panel (entity_editor/), not here.
    """

    @property
    def config_entry(self):  # noqa: D102
        return self.hass.config_entries.async_get_entry(self.handler)

    def __init__(self) -> None:
        """Initialize the options flow."""
        self._errors: dict[str, str] = {}

    def _get_runtime_config(self) -> dict | None:
        """Return the loaded runtime config for this entry if available."""
        domain_data = self.hass.data.get(DOMAIN, {})
        config_entry = self.config_entry
        if config_entry is None:
            return None
        return domain_data.get(config_entry.entry_id)

    def _discovery_busy(self) -> bool:
        """Return whether a discovery or rediscovery of the entry is running."""
        current_data = self._get_runtime_config() or {}
        return bool(current_data.get(BACKGROUND_DISCOVERY)) or rediscovery_running(
            self.hass, self.handler
        )

    async def async_step_init(self, user_input=None):  # noqa: D102
        self._errors = {}
        current_data = self._get_runtime_config()
        if current_data is None:
            return self.async_abort(reason="integration_busy")
        if self._discovery_busy():
            # Saving the options would reload the entry and cancel the discovery.
            return self.async_abort(reason="discovery_running")

        if user_input is not None:
            selected_action = user_input[OPTIONS_UPDATE_ACTION]
            if selected_action == OPTIONS_ACTION_RENAME_ENTITIES:
                return await self.async_step_rename_entities()
            if selected_action == OPTIONS_ACTION_SIDEBAR:
                return await self.async_step_sidebar()
            if selected_action == OPTIONS_ACTION_PLANT_DATA:
                return await self.async_step_plant_data()
            if selected_action == OPTIONS_ACTION_DECIMAL_PLACES:
                return await self.async_step_decimal_places()
            if selected_action == OPTIONS_ACTION_RESTORE_LEGACY_BACKUP:
                return await self.async_step_restore_legacy_backup()
            if selected_action == OPTIONS_ACTION_DELETE_LEGACY_BACKUP:
                return await self.async_step_delete_legacy_backup()
            return await self.async_step_parallel_requests()

        action_options = [OPTIONS_ACTION_PARALLEL_ONLY]
        if _decimal_place_candidates(current_data):
            action_options.append(OPTIONS_ACTION_DECIMAL_PLACES)
        action_options += [OPTIONS_ACTION_SIDEBAR, OPTIONS_ACTION_PLANT_DATA]
        # Offer the one-time v2 migration only while still on the IP-based scheme.
        if not current_data.get(CONF_NAME):
            action_options.append(OPTIONS_ACTION_RENAME_ENTITIES)
        # Left by the legacy-mode repair, until restored or deleted.
        if await async_load_legacy_mode_backup(self.hass, self.handler):
            action_options += [
                OPTIONS_ACTION_RESTORE_LEGACY_BACKUP,
                OPTIONS_ACTION_DELETE_LEGACY_BACKUP,
            ]

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        OPTIONS_UPDATE_ACTION,
                        default=OPTIONS_ACTION_PARALLEL_ONLY,
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=action_options,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            multiple=False,
                            translation_key="options_update_action",
                        )
                    ),
                }
            ),
            errors=self._errors,
        )

    async def async_step_decimal_places(self, user_input=None):
        """Choose writable values whose decimal places are handled (a hack)."""
        current_data = self._get_runtime_config()
        if current_data is None:
            return self.async_abort(reason="integration_busy")
        entry = self.config_entry
        candidates = _decimal_place_candidates(current_data)

        if user_input is not None and self._discovery_busy():
            # a (re)discovery started meanwhile: saving would reload the entry and cancel it
            return self.async_abort(reason="discovery_running")
        if user_input is not None:
            chosen = [
                uid
                for uid in user_input.get(
                    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION, []
                )
                if uid in candidates
            ]
            return self.async_create_entry(
                title="",
                data={
                    **entry.options,
                    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: chosen,
                },
            )

        writable = current_data[WRITABLE_DICT]
        stored = (
            current_data.get(ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION) or []
        )

        def label(uid: str) -> str:
            endpoint = writable[uid]
            unit = endpoint.get("unit", "")
            unit = "" if unit in INVISIBLE_UNITS else f" {unit}"
            return f"{endpoint['friendly_name']} ({endpoint.get('value')}{unit})"

        return self.async_show_form(
            step_id="decimal_places",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
                        default=[uid for uid in stored if uid in candidates],
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(value=uid, label=label(uid))
                                for uid in candidates
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            multiple=True,
                        )
                    ),
                }
            ),
        )

    async def async_step_sidebar(self, user_input=None):
        """Show or hide the plant card and the entity editor as sidebar entries.

        Stored outside the entry options, so toggling needs no reload.
        """
        entry = self.config_entry
        if user_input is not None:
            async_set_sidebar(
                self.hass,
                entry,
                bool(user_input[SIDEBAR_PANEL]),
                bool(user_input[SIDEBAR_EDITOR]),
                bool(user_input.get(CARD_STATISTICS, True)),
            )
            return self.async_create_entry(title="", data=dict(entry.options))
        return self.async_show_form(
            step_id="sidebar",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        SIDEBAR_PANEL, default=sidebar_enabled(self.hass, entry)
                    ): cv.boolean,
                    vol.Required(
                        SIDEBAR_EDITOR, default=editor_sidebar_enabled(self.hass, entry)
                    ): cv.boolean,
                    vol.Required(
                        CARD_STATISTICS,
                        default=card_statistics_enabled(self.hass, entry),
                    ): cv.boolean,
                }
            ),
        )

    async def async_step_plant_data(self, user_input=None):
        """Show the plant data of the entry (read only): instance UUID, deletion code, last upload and last raw data collection."""
        entry = self.config_entry
        if user_input is not None:
            return self.async_create_entry(title="", data=dict(entry.options))
        info = await async_get_upload_info(self.hass, entry.entry_id)
        collected_at = await async_get_raw_data_collected_at(self.hass, entry.entry_id)
        current = self._get_runtime_config() or {}
        last = info.get("last_upload_id")
        return self.async_show_form(
            step_id="plant_data",
            data_schema=vol.Schema({}),
            description_placeholders={
                "uuid": str(current.get(INSTANCE_UUID) or "–"),
                "code": info["code"],
                "last": f"{last} ({_local_time(info.get('last_upload_at')) or '–'})"
                if last
                else "–",
                "collected": _local_time(collected_at) or "–",
            },
        )

    async def async_step_restore_legacy_backup(self, user_input=None):
        """Put back the config backed up by the legacy-mode repair.

        This sets the deprecated legacy API mode again (and so its repair
        issue); the backup is deleted.
        """
        entry = self.config_entry
        backup = await async_load_legacy_mode_backup(self.hass, self.handler)
        if entry is None or backup is None:
            return self.async_abort(reason="backup_not_found")
        if user_input is not None and self._discovery_busy():
            # a (re)discovery started meanwhile: restoring would reload the entry and cancel it
            return self.async_abort(reason="discovery_running")
        if user_input is not None:
            options = await async_restore_legacy_mode_backup(self.hass, entry)
            if options is None:
                return self.async_abort(reason="backup_not_found")
            # the flow result becomes the options: keep the restored ones
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="restore_legacy_backup",
            data_schema=vol.Schema({}),
            description_placeholders={
                "created": _local_time(backup.get("created_at")) or "–",
                "issues_url": LEGACY_MODE_ISSUES_URL,
            },
        )

    async def async_step_delete_legacy_backup(self, user_input=None):
        """Delete the config backed up by the legacy-mode repair (no reload)."""
        entry = self.config_entry
        backup = await async_load_legacy_mode_backup(self.hass, self.handler)
        if entry is None or backup is None:
            return self.async_abort(reason="backup_not_found")
        if user_input is not None:
            await async_remove_legacy_mode_backup(self.hass, entry.entry_id)
            return self.async_create_entry(title="", data=dict(entry.options))
        return self.async_show_form(
            step_id="delete_legacy_backup",
            data_schema=vol.Schema({}),
            description_placeholders={
                "created": _local_time(backup.get("created_at")) or "–"
            },
        )

    async def async_step_rename_entities(self, user_input=None):
        """Opt-in migration from the IP-based scheme to the name-based v2 scheme.

        Re-keys the entry data and sets the RENAME_PENDING_FROM marker; the
        registry rewrite (unique_id + entity_id) is deferred to setup, so history
        is kept. Automations, scripts and templates must be updated by hand.
        """
        entry = self.config_entry
        if entry is None:
            return self.async_abort(reason="integration_busy")

        # Only migrate un-named (v1) installs; a name means fresh v2 or already
        # migrated -> refuse.
        if entry.data.get(CONF_NAME):
            return self.async_abort(reason="already_named_scheme")

        if user_input is not None and rediscovery_running(self.hass, self.handler):
            # a (re)discovery started meanwhile: saving would reload the entry and cancel it
            return self.async_abort(reason="discovery_running")
        if user_input is not None:
            name = str(user_input[CONF_NAME]).strip()
            new_stable = slugify(name)

            for other_entry in self.hass.config_entries.async_entries(DOMAIN):
                if slugify(other_entry.data.get(CONF_NAME)) == new_stable or (
                    other_entry is not entry
                    and _entry_stable_id(other_entry) == new_stable
                ):
                    return self.async_abort(reason="single_instance_allowed")

            # The options flow and the pending promotion keep the newer selection
            # in entry.options, and setup merges options over data. Fold them
            # into data so everything is re-keyed once, then clear the options:
            # no stale old keys or old stable id can be merged back in.
            data = {**entry.data, **entry.options}
            # The stable id comes from entry.data only; an options copy may be stale.
            old_stable = _entry_stable_id(entry)
            old_uid_prefix = "eta_" + old_stable + "_"
            new_uid_prefix = "eta_" + new_stable + "_"

            def _swap_uid(key):
                if key.startswith(old_uid_prefix):
                    return new_uid_prefix + key[len(old_uid_prefix) :]
                return key

            # Re-key dicts + chosen lists and freeze the new id; defer the
            # registry rewrite to setup via RENAME_PENDING_FROM (a live unique_id
            # change is ignored). Title switches to the name.
            for dict_name in (
                FLOAT_DICT,
                SWITCHES_DICT,
                TEXT_DICT,
                WRITABLE_DICT,
                PENDING_DICT,
            ):
                dct = data.get(dict_name)
                if isinstance(dct, dict):
                    data[dict_name] = {_swap_uid(k): v for k, v in dct.items()}
            for chosen_name in (
                CHOSEN_FLOAT_SENSORS,
                CHOSEN_SWITCHES,
                CHOSEN_TEXT_SENSORS,
                CHOSEN_WRITABLE_SENSORS,
                CHOSEN_PENDING_SENSORS,
                ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION,
            ):
                lst = data.get(chosen_name)
                if isinstance(lst, list):
                    data[chosen_name] = [_swap_uid(x) for x in lst]
            data[RENAME_PENDING_FROM] = old_stable
            data[STABLE_ID] = new_stable
            data[CONF_NAME] = name
            # One update, so the reload never sees re-keyed data next to old options.
            self.hass.config_entries.async_update_entry(
                entry, data=data, options={}, title=name
            )
            return self.async_create_entry(title="", data={})

        # Warning as a red box: HA renders `errors` in red (markdown can't).
        self._errors = {"base": "migration_warning"}
        return self.async_show_form(
            step_id="rename_entities",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME, default=entry.data.get(CONF_NAME, "")
                    ): vol.All(str, vol.Length(min=1)),
                }
            ),
            errors=self._errors,
        )

    async def async_step_parallel_requests(self, user_input=None):
        """Update only the max number of parallel API requests."""
        current_data = self._get_runtime_config()
        if current_data is None:
            return self.async_abort(reason="integration_busy")

        parallel_request_options = ["1", "2", "3", "5", "8", "10", "15"]
        default_parallel_requests = str(
            current_data.get(MAX_PARALLEL_REQUESTS, DEFAULT_MAX_PARALLEL_REQUESTS)
        )
        if default_parallel_requests not in parallel_request_options:
            default_parallel_requests = str(DEFAULT_MAX_PARALLEL_REQUESTS)

        update_interval_options = ["20", "30", "60", "90", "120"]
        default_update_interval = str(
            current_data.get(UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        )
        if default_update_interval not in update_interval_options:
            default_update_interval = str(DEFAULT_UPDATE_INTERVAL)

        if user_input is not None and self._discovery_busy():
            # a (re)discovery started meanwhile: saving would reload the entry and cancel it
            return self.async_abort(reason="discovery_running")
        if user_input is not None:
            self.max_parallel_requests = int(user_input[MAX_PARALLEL_REQUESTS])
            self.update_interval = int(user_input[UPDATE_INTERVAL])
            data = {
                CHOSEN_FLOAT_SENSORS: current_data[CHOSEN_FLOAT_SENSORS],
                CHOSEN_SWITCHES: current_data[CHOSEN_SWITCHES],
                CHOSEN_TEXT_SENSORS: current_data[CHOSEN_TEXT_SENSORS],
                CHOSEN_WRITABLE_SENSORS: current_data[CHOSEN_WRITABLE_SENSORS],
                CHOSEN_PENDING_SENSORS: current_data.get(CHOSEN_PENDING_SENSORS, []),
                FLOAT_DICT: current_data[FLOAT_DICT],
                SWITCHES_DICT: current_data[SWITCHES_DICT],
                TEXT_DICT: current_data[TEXT_DICT],
                WRITABLE_DICT: current_data[WRITABLE_DICT],
                PENDING_DICT: current_data.get(PENDING_DICT, {}),
                MAX_PARALLEL_REQUESTS: self.max_parallel_requests,
                UPDATE_INTERVAL: self.update_interval,
                CONF_HOST: current_data[CONF_HOST],
                CONF_PORT: current_data[CONF_PORT],
                ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION: current_data.get(
                    ADVANCED_OPTIONS_IGNORE_DECIMAL_PLACES_RESTRICTION, []
                ),
                FORCE_LEGACY_MODE: current_data[FORCE_LEGACY_MODE],
                READ_ONLY: is_read_only(current_data),
            }
            return self.async_create_entry(title="", data=data)

        return self.async_show_form(
            step_id="parallel_requests",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        MAX_PARALLEL_REQUESTS, default=default_parallel_requests
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(value=value, label=str(value))
                                for value in parallel_request_options
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            multiple=False,
                        )
                    ),
                    vol.Required(
                        UPDATE_INTERVAL, default=default_update_interval
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(value=v, label=f"{v}s")
                                for v in update_interval_options
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            multiple=False,
                        )
                    ),
                }
            ),
            errors=self._errors,
        )
