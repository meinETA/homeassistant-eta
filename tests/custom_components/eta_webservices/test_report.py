"""Tests for the websocket command of the problem report."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eta_webservices import report
from custom_components.eta_webservices.const import DOMAIN
from homeassistant.exceptions import HomeAssistantError


@pytest.fixture
def entry(hass):
    """An entry that is not loaded: a report must be possible then too."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    report.async_setup_report(hass)
    return entry


async def _send(hass, hass_ws_client, token=None, **msg):
    client = await (hass_ws_client(hass, token) if token else hass_ws_client(hass))
    await client.send_json({"id": 1, "type": f"{DOMAIN}/report", **msg})
    return await client.receive_json()


@pytest.mark.parametrize("history", [False, True])
async def test_report_uploads_the_text(hass, hass_ws_client, entry, history) -> None:
    """The trimmed text goes with the upload."""
    with patch.object(report, "async_upload_entry", AsyncMock()) as send:
        answer = await _send(
            hass,
            hass_ws_client,
            entry_id=entry.entry_id,
            text="  Buffer missing\n",
            history=history,
        )
    assert answer["result"] == {}
    send.assert_awaited_once_with(
        hass, entry, with_history=history, report={"text": "Buffer missing"}
    )


@pytest.mark.parametrize("text", ["", "  \n ", "x" * (report.MAX_TEXT + 1)])
async def test_report_needs_a_text(hass, hass_ws_client, entry, text) -> None:
    """Empty and too long texts are refused, nothing is sent."""
    with patch.object(report, "async_upload_entry", AsyncMock()) as send:
        answer = await _send(hass, hass_ws_client, entry_id=entry.entry_id, text=text)
    assert answer["error"]["code"] == "invalid_format"
    send.assert_not_awaited()


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (
            HomeAssistantError(
                translation_domain=DOMAIN, translation_key="upload_rate_limited"
            ),
            "upload_rate_limited",
        ),
        (HomeAssistantError("no key"), "upload_failed"),
        (ValueError("unexpected"), "upload_failed"),
    ],
)
async def test_report_errors(hass, hass_ws_client, entry, error, code) -> None:
    """The window gets a code it has a text for."""
    with patch.object(report, "async_upload_entry", AsyncMock(side_effect=error)):
        answer = await _send(hass, hass_ws_client, entry_id=entry.entry_id, text="x")
    assert answer["error"]["code"] == code


async def test_report_unknown_entry(hass, hass_ws_client, entry) -> None:
    """Only entries of this integration."""
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    answer = await _send(hass, hass_ws_client, entry_id=other.entry_id, text="x")
    assert answer["error"]["code"] == "not_found"


async def test_report_is_for_admins(
    hass, hass_ws_client, hass_read_only_access_token, entry
) -> None:
    """Other users cannot send plant data."""
    with patch.object(report, "async_upload_entry", AsyncMock()) as send:
        answer = await _send(
            hass,
            hass_ws_client,
            hass_read_only_access_token,
            entry_id=entry.entry_id,
            text="x",
        )
    assert answer["error"]["code"] == "unauthorized"
    send.assert_not_awaited()


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("a@example.com", {"text": "x", "email": "a@example.com"}),
        ("", {"text": "x"}),
        ("no address", None),
    ],
)
async def test_report_email(hass, hass_ws_client, entry, email, expected) -> None:
    """The address is optional, a wrong one is refused."""
    with patch.object(report, "async_upload_entry", AsyncMock()) as send:
        answer = await _send(
            hass, hass_ws_client, entry_id=entry.entry_id, text="x", email=email
        )
    if expected is None:
        assert answer["error"]["code"] == "invalid_format"
        send.assert_not_awaited()
    else:
        assert send.await_args.kwargs["report"] == expected
