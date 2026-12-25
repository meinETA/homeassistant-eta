"""Tests for the ETA API module."""

import asyncio
import re
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientError, ClientResponseError, ClientSession, ClientTimeout
import pytest

from custom_components.eta_webservices import api as api_module
from custom_components.eta_webservices._api import retry as retry_module
from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices._api.sensor_discovery_v12 import (
    SensorDiscoveryV12,
)
from custom_components.eta_webservices.api import (
    ENDPOINT_TYPE_FORCED_NUMBER,
    FAILED_RAW_RESPONSE_ATTRIBUTE,
    EtaAPI,
    EtaApiVersionCheckError,
    failed_raw_response,
    is_failed_raw_response,
)
from custom_components.eta_webservices.const import (
    CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT,
    CUSTOM_UNIT_TIMESLOT,
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE,
)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (TimeoutError(), "timed out after 20 s"),
        (KeyError("api"), "failed: KeyError('api')"),
    ],
)
@pytest.mark.asyncio
async def test_get_all_sensors_fails_if_version_check_fails(
    monkeypatch, error, message
):
    """A failed API version check fails the discovery instead of guessing a mode."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(side_effect=error)
    v11 = MagicMock()
    v12 = MagicMock()
    monkeypatch.setattr("custom_components.eta_webservices.api.SensorDiscoveryV11", v11)
    monkeypatch.setattr("custom_components.eta_webservices.api.SensorDiscoveryV12", v12)
    raw_responses: dict[str, str] = {}

    with pytest.raises(EtaApiVersionCheckError, match=re.escape(message)) as exc:
        await api.get_all_sensors(
            False, {}, {}, {}, {}, {}, raw_responses=raw_responses
        )

    assert exc.value.__cause__ is error
    v11.assert_not_called()
    v12.assert_not_called()
    # the recording of raw responses ends nevertheless
    assert api._http.raw_responses is None


@pytest.mark.asyncio
async def test_get_all_sensors_version_check_times_out(monkeypatch):
    """A version check which hangs is stopped after API_VERSION_CHECK_TIMEOUT."""
    monkeypatch.setattr(api_module, "API_VERSION_CHECK_TIMEOUT", 0.01)
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)

    async def hang():
        await asyncio.sleep(10)

    api.is_correct_api_version = hang

    with pytest.raises(EtaApiVersionCheckError, match="timed out"):
        await api.get_all_sensors(False, {}, {}, {}, {}, {})


@pytest.mark.asyncio
async def test_get_all_sensors_reports_progress_for_v12_route(monkeypatch):
    """Test progress callback receives startup updates and v1.2 route is used."""
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)

    route_calls: dict[str, int] = {"v11": 0, "v12": 0}
    progress_updates: list[tuple[str, float | None]] = []

    class FakeDiscoveryV12:
        """Fake v1.2 discovery implementation."""

        def __init__(self, http_client, progress_callback=None, stable_id=None) -> None:
            self._progress_callback = progress_callback

        async def get_all_sensors(
            self, float_dict, switches_dict, text_dict, writable_dict, pending_dict
        ):
            route_calls["v12"] += 1
            if self._progress_callback is not None:
                self._progress_callback("fake-v12-running", 0.4)

    class FakeDiscoveryV11:
        """Fake v1.1 discovery implementation."""

        def __init__(self, http_client, progress_callback=None, stable_id=None) -> None:
            self._progress_callback = progress_callback

        async def get_all_sensors(
            self, float_dict, switches_dict, text_dict, writable_dict, pending_dict
        ):
            route_calls["v11"] += 1

    monkeypatch.setattr(
        "custom_components.eta_webservices.api.SensorDiscoveryV11",
        FakeDiscoveryV11,
    )
    monkeypatch.setattr(
        "custom_components.eta_webservices.api.SensorDiscoveryV12",
        FakeDiscoveryV12,
    )

    result = await api.get_all_sensors(
        False,
        {},
        {},
        {},
        {},
        {},
        progress_callback=lambda msg, prog: progress_updates.append((msg, prog)),
    )

    assert result is True
    assert route_calls["v12"] == 1
    assert route_calls["v11"] == 0
    assert ("Checking ETA API version", 0.01) in progress_updates
    assert ("Using ETA API v1.2 discovery mode", 0.05) in progress_updates
    assert ("fake-v12-running", 0.4) in progress_updates


@pytest.mark.parametrize(
    ("load_fixture", "is_v12"),
    [
        pytest.param("", True, id="default-v12"),
        pytest.param("", False, id="default-v11"),
        pytest.param("additional_data", True, id="additional_data-v12"),
        pytest.param("additional_data", False, id="additional_data-v11"),
    ],
    indirect=["load_fixture"],
)
@pytest.mark.asyncio
async def test_get_all_sensors(load_fixture, is_v12):
    """Test get_all_sensors with real fixture data for both API v1.1 and v1.2.

    This test verifies:
    - Public get_all_sensors() method routes to v12 when API version >= 1.2, v11 otherwise
    - Mock HTTP responses are properly used
    - Endpoints are correctly parsed
    - Sensor values are fetched and added to the correct dictionaries
    - All dictionaries are populated with expected entries
    - endpoint_type, value, scale_factor, dec_places are present on entries
    - Switches carry the correct on_value and off_value from the fixture
    """
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    ref_file = (
        "api_assignment_reference_values_v12.json"
        if is_v12
        else "api_assignment_reference_values_v11.json"
    )
    reference_values = load_fixture(ref_file)

    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=is_v12)

    def create_mock_response(url_path: str):
        response = AsyncMock()
        if url_path in api_endpoint_data:
            response.text = AsyncMock(return_value=api_endpoint_data[url_path])
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    async def mock_get_request(suffix):
        return create_mock_response(suffix)

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}
    pending_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, pending_dict
    )

    assert result is is_v12

    expected_float_entries = reference_values.get("float_dict", {})
    expected_switches_entries = reference_values.get("switches_dict", {})
    expected_text_entries = reference_values.get("text_dict", {})
    expected_writable_entries = reference_values.get("writable_dict", {})
    expected_pending_entries = reference_values.get("pending_dict", {})

    # Verify length of dictionaries
    assert len(float_dict) == len(expected_float_entries), (
        f"len(float_dict) is not equal to {len(expected_float_entries)}"
    )
    assert len(text_dict) == len(expected_text_entries), (
        f"len(text_dict) is not equal to {len(expected_text_entries)}"
    )
    assert len(writable_dict) == len(expected_writable_entries), (
        f"len(writable_dict) is not equal to {len(expected_writable_entries)}"
    )
    assert len(switches_dict) == len(expected_switches_entries), (
        f"len(switches_dict) is not equal to {len(expected_switches_entries)}"
    )
    assert len(pending_dict) == len(expected_pending_entries), (
        f"len(pending_dict) is not equal to {len(expected_pending_entries)}"
    )

    # Check float_dict entries
    for expected_key, expected_value in expected_float_entries.items():
        assert expected_key in float_dict, (
            f"Expected key '{expected_key}' not found in float_dict"
        )
        actual_entry = float_dict[expected_key]

        assert actual_entry["url"] == expected_value["url"], (
            f"URL mismatch for {expected_key}: "
            f"expected {expected_value['url']}, got {actual_entry['url']}"
        )
        assert actual_entry["unit"] == expected_value["unit"], (
            f"Unit mismatch for {expected_key}: "
            f"expected {expected_value['unit']}, got {actual_entry['unit']}"
        )
        assert actual_entry["friendly_name"] == expected_value["friendly_name"], (
            f"Friendly name mismatch for {expected_key}"
        )
        assert actual_entry["endpoint_type"] == expected_value["endpoint_type"], (
            f"Endpoint type mismatch for {expected_key}"
        )
        if isinstance(actual_entry.get("value"), (int, float)):
            assert (
                abs(actual_entry.get("value", 0) - expected_value.get("value", 0))
                < 0.01
            ), (
                f"Value mismatch for {expected_key}: "
                f"expected {expected_value.get('value')}, got {actual_entry.get('value')}"
            )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_invalid"] == expected_value["is_invalid"], (
            f"Is invalid mismatch for {expected_key}"
        )

    # Check writable_dict entries
    for expected_key, expected_value in expected_writable_entries.items():
        assert expected_key in writable_dict, (
            f"Expected key '{expected_key}' not found in writable_dict"
        )
        actual_entry = writable_dict[expected_key]

        assert actual_entry["url"] == expected_value["url"], (
            f"URL mismatch for {expected_key}"
        )
        assert actual_entry["unit"] == expected_value["unit"], (
            f"Unit mismatch for {expected_key}"
        )
        assert actual_entry["value"] == expected_value["value"], (
            f"Data mismatch for {expected_key}"
        )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_invalid"] == expected_value["is_invalid"], (
            f"Is invalid mismatch for {expected_key}"
        )

        if expected_value.get("valid_values") is not None:
            assert actual_entry.get("valid_values") is not None, (
                f"Valid values missing for writable entry {expected_key}"
            )
            expected_vv = expected_value["valid_values"]
            actual_vv = actual_entry["valid_values"]

            assert actual_vv.get("scaled_min_value") == expected_vv.get(
                "scaled_min_value"
            ), f"Scaled min value mismatch for {expected_key}"
            assert actual_vv.get("scaled_max_value") == expected_vv.get(
                "scaled_max_value"
            ), f"Scaled max value mismatch for {expected_key}"
            assert actual_vv.get("scale_factor") == expected_vv.get("scale_factor"), (
                f"Scale factor mismatch for {expected_key}"
            )
            assert actual_vv.get("dec_places") == expected_vv.get("dec_places"), (
                f"Dec places mismatch for {expected_key}"
            )

    # Check switches_dict entries
    for expected_key, expected_value in expected_switches_entries.items():
        assert expected_key in switches_dict, (
            f"Expected key '{expected_key}' not found in switches_dict"
        )
        actual_entry = switches_dict[expected_key]

        assert actual_entry["url"] == expected_value["url"], (
            f"URL mismatch for {expected_key}"
        )
        assert actual_entry["unit"] == expected_value["unit"], (
            f"Unit mismatch for {expected_key}"
        )
        assert actual_entry["value"] == expected_value["value"], (
            f"Data mismatch for {expected_key}"
        )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_invalid"] == expected_value["is_invalid"], (
            f"Is invalid mismatch for {expected_key}"
        )

        assert actual_entry.get("valid_values") is not None, (
            f"Valid values missing for switch {expected_key}"
        )
        assert actual_entry["valid_values"].get("on_value") == expected_value[
            "valid_values"
        ].get("on_value"), (
            f"on_value mismatch for switch {expected_key}: "
            f"expected {expected_value['valid_values'].get('on_value')}, "
            f"got {actual_entry['valid_values'].get('on_value')}"
        )
        assert actual_entry["valid_values"].get("off_value") == expected_value[
            "valid_values"
        ].get("off_value"), (
            f"off_value mismatch for switch {expected_key}: "
            f"expected {expected_value['valid_values'].get('off_value')}, "
            f"got {actual_entry['valid_values'].get('off_value')}"
        )

    # Check text_dict entries
    for expected_key, expected_value in expected_text_entries.items():
        assert expected_key in text_dict, (
            f"Expected key '{expected_key}' not found in text_dict"
        )
        actual_entry = text_dict[expected_key]

        assert actual_entry["url"] == expected_value["url"], (
            f"URL mismatch for {expected_key}"
        )
        assert actual_entry["unit"] == expected_value["unit"], (
            f"Unit mismatch for {expected_key}"
        )
        assert actual_entry["value"] == expected_value["value"], (
            f"Data mismatch for {expected_key}"
        )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_invalid"] == expected_value["is_invalid"], (
            f"Is invalid mismatch for {expected_key}"
        )

    # Check pending_dict entries
    for expected_key, expected_value in expected_pending_entries.items():
        assert expected_key in pending_dict, (
            f"Expected key '{expected_key}' not found in pending_dict"
        )
        actual_entry = pending_dict[expected_key]

        assert actual_entry["url"] == expected_value["url"], (
            f"URL mismatch for {expected_key}"
        )
        assert actual_entry["unit"] == expected_value["unit"], (
            f"Unit mismatch for {expected_key}"
        )
        assert actual_entry["value"] == expected_value["value"], (
            f"Data mismatch for {expected_key}"
        )
        assert actual_entry["is_writable"] == expected_value["is_writable"], (
            f"Is writable mismatch for {expected_key}"
        )
        assert actual_entry["is_invalid"] == expected_value["is_invalid"], (
            f"Is invalid mismatch for {expected_key}"
        )


@pytest.mark.asyncio
async def test_get_all_sensors_v12_handles_exceptions():
    """Test that get_all_sensors (v1.2) handles exceptions gracefully.

    This test verifies:
    - Invalid endpoints that raise exceptions are caught and logged
    - Processing continues even if some endpoints are invalid
    - Valid endpoints are still added to dictionaries
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock is_correct_api_version to return True (v1.2+)
    api.is_correct_api_version = AsyncMock(return_value=True)

    # Mock menu response with valid and invalid endpoints
    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10111" name="WW">'
        '<object uri="/120/10111/0/0/12271" name="Valid"/>'
        '<object uri="/120/10111/0/0/99999" name="Invalid"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    # Mock varinfo response for valid endpoint
    valid_varinfo_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo/120/10111/0/0/12271">'
        '<variable uri="120/10111/0/0/12271" name="Valid" fullName="Valid" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0" isWritable="0">'
        "<type>DEFAULT</type>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )

    # Mock var response for valid endpoint
    valid_var_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10111/0/0/12271" strValue="50" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">500</value>'
        "</eta>"
    )

    # Error response for invalid endpoint
    error_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<error>Invalid endpoint</error>"
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        if "/user/menu" in suffix:
            response.text = AsyncMock(return_value=menu_xml)
        elif "/user/varinfo" in suffix and "12271" in suffix:
            response.text = AsyncMock(return_value=valid_varinfo_xml)
        elif "/user/var" in suffix and "12271" in suffix:
            response.text = AsyncMock(return_value=valid_var_xml)
        else:
            # Invalid endpoints return error or cause parsing errors
            response.text = AsyncMock(return_value=error_xml)
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is True
    # Valid sensor should be in float_dict
    assert len(float_dict) > 0, "Valid float sensor should be added to float_dict"
    # Invalid endpoint should be skipped, not cause the method to fail
    # The method should complete without raising an exception


FALLBACK_MENU_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1"><menu>'
    '<fub uri="/120/10101" name="HK">'
    '<object uri="/120/10101/0/0/12197" name="Temperature"/>'
    '<object uri="/120/10101/0/0/12080" name="Switch"/>'
    '<object uri="/120/10101/0/0/12132" name="Setpoint"/>'
    "</fub></menu></eta>"
)
FALLBACK_VAR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
    '<value uri="/user/var/{uri}" strValue="20" unit="°C" decPlaces="0" '
    'scaleFactor="10" advTextOffset="0">200</value></eta>'
)
FALLBACK_ERROR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
    "<error>Illegal resource identifier</error></eta>"
)


def _varinfo_failing_api(varinfo_error):
    """Return a v1.2 EtaAPI whose varinfo requests all fail, and the var ones work.

    :param varinfo_error: Callable(suffix) returning the exception to raise for a
        varinfo request, or None to answer it with an error answer of the terminal
    """
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.1", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)

    async def mock_get_request(suffix):
        response = AsyncMock()
        if suffix == "/user/menu":
            response.text = AsyncMock(return_value=FALLBACK_MENU_XML)
        elif suffix.startswith("/user/varinfo/"):
            if (err := varinfo_error(suffix)) is not None:
                raise err
            response.text = AsyncMock(return_value=FALLBACK_ERROR_XML)
        elif suffix.startswith("/user/var/") and suffix.count("/") > 5:
            uri = suffix.removeprefix("/user/var/")
            response.text = AsyncMock(return_value=FALLBACK_VAR_XML.format(uri=uri))
        else:
            response.text = AsyncMock(return_value=FALLBACK_ERROR_XML)
        return response

    api._http.get_request = mock_get_request
    return api


@pytest.mark.parametrize(
    "varinfo_error",
    [
        pytest.param(lambda suffix: None, id="error-answers"),
        pytest.param(lambda suffix: ValueError("bad body"), id="unreadable"),
        pytest.param(
            lambda suffix: TimeoutError() if suffix.endswith("12197") else None,
            id="mostly-answered",
        ),
    ],
)
async def test_get_all_sensors_v12_falls_back_to_v11_without_varinfo(
    varinfo_error, caplog
):
    """If no varinfo request of a v1.2 terminal can be read, v1.1 is used."""
    api = _varinfo_failing_api(varinfo_error)
    dicts = [{}, {}, {}, {}, {}]
    progress = []

    result = await api.get_all_sensors(
        False, *dicts, progress_callback=lambda msg, value: progress.append(msg)
    )

    assert result is False
    assert api.varinfo_fallback is True
    float_dict = dicts[0]
    assert {endpoint["url"] for endpoint in float_dict.values()} == {
        "/120/10101/0/0/12197",
        "/120/10101/0/0/12080",
        "/120/10101/0/0/12132",
    }, "the v1.1 discovery classifies the endpoints by their var answers"
    assert "using the compatibility discovery instead" in caplog.text
    assert any("varinfo endpoint not readable" in msg for msg in progress)


async def test_get_all_sensors_v12_no_fallback_if_terminal_unreachable():
    """If most varinfo requests fail transiently, the terminal is unreachable.

    The discovery stays in v1.2 mode and reports the endpoints as unread,
    since the v1.1 discovery would fail the same way.
    """
    api = _varinfo_failing_api(
        lambda suffix: None if suffix == "/user/varinfo//120/10101" else TimeoutError()
    )
    dicts = [{}, {}, {}, {}, {}]
    unread = {}

    result = await api.get_all_sensors(False, *dicts, unread_endpoints=unread)

    assert result is True
    assert api.varinfo_fallback is False
    assert not any(dicts)
    assert set(unread) == {
        "/120/10101/0/0/12197",
        "/120/10101/0/0/12080",
        "/120/10101/0/0/12132",
    }


async def test_get_all_sensors_resets_varinfo_fallback():
    """A later discovery which can read the varinfo requests clears the flag."""
    api = _varinfo_failing_api(lambda suffix: None)
    await api.get_all_sensors(False, {}, {}, {}, {}, {})
    assert api.varinfo_fallback is True

    api.is_correct_api_version = AsyncMock(return_value=False)
    await api.get_all_sensors(False, {}, {}, {}, {}, {})
    assert api.varinfo_fallback is False


@pytest.mark.parametrize("is_v12", [True, False], ids=["v12", "v11"])
@pytest.mark.asyncio
async def test_get_all_sensors_skips_duplicates(is_v12):
    """Test that get_all_sensors skips duplicate endpoints for both v1.1 and v1.2.

    This test verifies:
    - Same URI appearing multiple times in the menu is only processed once
    - Holds for both v1.1 (checks /user/var call count) and v1.2 (checks /user/varinfo call count)
    """
    dup_uri = "/120/10111/0/0/12271"

    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=is_v12)

    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10111" name="WW">'
        f'<object uri="{dup_uri}" name="Test1"/>'
        f'<object uri="{dup_uri}" name="Test2"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    varinfo_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        f'<varInfo uri="/user/varinfo{dup_uri}">'
        f'<variable uri="{dup_uri[1:]}" name="Test" fullName="Test" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0" isWritable="0">'
        "<type>DEFAULT</type>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )

    var_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        f'<value uri="/user/var{dup_uri}" strValue="20" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">200</value>'
        "</eta>"
    )

    call_count = {}

    async def mock_get_request(suffix):
        call_count[suffix] = call_count.get(suffix, 0) + 1
        response = AsyncMock()
        if "/user/menu" in suffix:
            response.text = AsyncMock(return_value=menu_xml)
        elif "/user/varinfo" in suffix:
            response.text = AsyncMock(return_value=varinfo_xml)
        elif "/user/var" in suffix:
            response.text = AsyncMock(return_value=var_xml)
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is is_v12

    varinfo_key = "/user/varinfo/" + dup_uri
    var_key = "/user/var/" + dup_uri

    # Both keys must be queried at most once — v11 never calls varinfo (count stays 0),
    # v12 calls both exactly once.
    assert call_count.get(varinfo_key, 0) <= 1, (
        f"Duplicate endpoint varinfo should be queried at most once, "
        f"but was queried {call_count.get(varinfo_key, 0)} times"
    )
    assert call_count.get(var_key, 0) <= 1, (
        f"Duplicate endpoint var should be queried at most once, "
        f"but was queried {call_count.get(var_key, 0)} times"
    )


@pytest.mark.parametrize(
    "load_fixture",
    ["", "additional_data"],
    indirect=True,
    ids=["default", "additional_data"],
)
@pytest.mark.parametrize("is_v12", [True, False], ids=["v12", "v11"])
@pytest.mark.asyncio
async def test_get_all_sensors_unique_ids(load_fixture, is_v12):
    """Test that get_all_sensors produces no duplicate keys across all 5 dictionaries.

    This test verifies:
    - Every key in float_dict, switches_dict, text_dict, writable_dict, and pending_dict
      is globally unique — no key appears in more than one dictionary
    - Holds for both v1.1 and v1.2 discovery paths
    """
    api_endpoint_data = load_fixture("api_endpoint_data.json")

    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=is_v12)

    def create_mock_response(url_path: str):
        response = AsyncMock()
        if url_path in api_endpoint_data:
            response.text = AsyncMock(return_value=api_endpoint_data[url_path])
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    async def mock_get_request(suffix):
        return create_mock_response(suffix)

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}
    pending_dict = {}

    await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, pending_dict
    )

    all_dicts = {
        "float_dict": float_dict,
        "switches_dict": switches_dict,
        "text_dict": text_dict,
        "writable_dict": writable_dict,
        "pending_dict": pending_dict,
    }

    seen: dict[str, str] = {}
    for dict_name, d in all_dicts.items():
        for key in d:
            assert key not in seen, (
                f"Key '{key}' appears in both '{seen[key]}' and '{dict_name}'"
            )
            seen[key] = dict_name


@pytest.mark.asyncio
async def test_get_all_sensors_v11_distinguishes_sensor_types():
    """Test that get_all_sensors (v1.1) correctly identifies sensor types.

    This test verifies:
    - Float sensors are identified by unit in float_sensor_units
    - Switches are identified by empty unit and values 1802/1803
    - Text sensors are added only if they have non-empty values
    - Writable sensors are identified by unit in writable_sensor_units
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock is_correct_api_version to return False (v1.1)
    api.is_correct_api_version = AsyncMock(return_value=False)

    # Menu with different sensor types
    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10101" name="HK">'
        '<object uri="/120/10101/0/0/12197" name="FloatSensor"/>'
        '<object uri="/120/10101/0/0/12080" name="SwitchSensor"/>'
        '<object uri="/120/10101/0/0/12132" name="WritableSensor"/>'
        '<object uri="/120/10101/0/0/12476" name="TextSensor"/>'
        '<object uri="/120/10101/0/0/12477" name="StandbyStatus"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    # Float sensor (°C)
    float_var = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12197" strValue="20" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">200</value>'
        "</eta>"
    )

    # Switch sensor (empty unit, codes 1802/1803)
    switch_var = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12080" strValue="Ein" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="1802">1803</value>'
        "</eta>"
    )

    # Writable sensor (°C, writable unit)
    writable_var = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12132" strValue="30" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">300</value>'
        "</eta>"
    )

    # Text sensor (empty unit, empty value)
    text_var = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12476" strValue="" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0">0</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        if "/user/menu" in suffix:
            response.text = AsyncMock(return_value=menu_xml)
        elif "12197" in suffix:
            response.text = AsyncMock(return_value=float_var)
        elif "12080" in suffix:
            response.text = AsyncMock(return_value=switch_var)
        elif "12132" in suffix:
            response.text = AsyncMock(return_value=writable_var)
        elif "12476" in suffix:
            response.text = AsyncMock(return_value=text_var)
        elif "12477" in suffix:
            response.text = AsyncMock(
                return_value='<eta><value unit="" strValue="Standby" '
                'advTextOffset="0"/></eta>'
            )
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is False
    # Verify sensor type identification
    assert len(float_dict) > 0, "Float sensor should be added"
    assert len(switches_dict) > 0, "Switch should be added"
    assert len(writable_dict) > 0, "Writable sensor should be added"
    (text_endpoint,) = text_dict.values()
    assert text_endpoint["url"] == "/120/10101/0/0/12477"
    assert text_endpoint["value"] == "Standby"


async def test_get_all_sensors_v11_keeps_individual_timeslot_metadata():
    """Each timeslot takes its precision and scale from its own response."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "eta", 8080)
    first_uri = "/120/10101/12113/0/1082"
    second_uri = "/120/10101/12113/0/1083"
    responses = {
        f"/user/var/{first_uri}": (
            '<eta><value unit="°C" strValue="06:00 - 08:00 21,5" '
            'scaleFactor="10" decPlaces="1" advTextOffset="0">215</value></eta>'
        ),
        f"/user/var/{second_uri}": (
            '<eta><value unit="°C" strValue="08:00 - 10:00 22" '
            'scaleFactor="1" decPlaces="0" advTextOffset="0">22</value></eta>'
        ),
    }
    api._http.get_text = AsyncMock(side_effect=responses.__getitem__)
    api._http.get_sensors_dict = AsyncMock(
        return_value={"_HK_First": [first_uri], "_HK_Second": [second_uri]}
    )
    texts, writables = {}, {}

    await api.get_all_sensors(True, {}, {}, texts, writables, {})

    assert {endpoint["unit"] for endpoint in texts.values()} == {
        CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
    }
    metadata = {
        endpoint["url"]: endpoint["valid_values"] for endpoint in writables.values()
    }
    assert {
        uri: (values["scale_factor"], values["dec_places"])
        for uri, values in metadata.items()
    } == {first_uri: (10, 1), second_uri: (1, 0)}

    responses[f"/user/var/{second_uri}"] = (
        '<eta><value unit="°C" strValue="08:00 - 10:00 22,00" '
        'scaleFactor="100" decPlaces="2" advTextOffset="0">2200</value></eta>'
    )
    api._http.get_sensors_dict.return_value = {"_HK_Second": [second_uri]}
    later_writables = {}

    await api.get_all_sensors(True, {}, {}, {}, later_writables, {})

    (later_endpoint,) = later_writables.values()
    assert later_endpoint["valid_values"]["scale_factor"] == 100
    assert later_endpoint["valid_values"]["dec_places"] == 2
    assert metadata[second_uri]["scale_factor"] == 1
    assert metadata[second_uri]["dec_places"] == 0


@pytest.mark.parametrize("value", ["-", "06:00 -"])
async def test_get_all_sensors_v11_keeps_incomplete_timeslots_as_text(value):
    """Values without an end time still go through ordinary classification."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "eta", 8080)
    uri = "/120/10101/12113/0/1082"
    api._http.get_sensors_dict = AsyncMock(return_value={"_HK_Status": [uri]})
    api._http.get_text = AsyncMock(
        return_value=f'<eta><value unit="" strValue="{value}" advTextOffset="0"/></eta>'
    )
    texts, writables = {}, {}

    await api.get_all_sensors(True, {}, {}, texts, writables, {})

    (endpoint,) = texts.values()
    assert endpoint["unit"] == ""
    assert endpoint["value"] == value
    assert not writables


@pytest.mark.parametrize(
    ("unit", "raw_value", "scale_factor", "dec_places_attr", "endpoint_type"),
    [
        pytest.param(
            "",
            "3600.1",
            1,
            ' decPlaces="0"',
            ENDPOINT_TYPE_FORCED_NUMBER,
            id="unscaled",
        ),
        pytest.param(
            "", "36001", 10, ' decPlaces="0"', ENDPOINT_TYPE_FORCED_NUMBER, id="scaled"
        ),
        pytest.param(
            "", "36001", 10, "", ENDPOINT_TYPE_FORCED_NUMBER, id="no-decimal-places"
        ),
        pytest.param("s", "36001", 10, ' decPlaces="0"', "TEXT", id="explicit-unit"),
    ],
)
async def test_get_all_sensors_v11_discovers_loadtime(
    unit, raw_value, scale_factor, dec_places_attr, endpoint_type
):
    """A loadtime is discovered as read-only seconds with its full precision."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "eta", 8080)
    uri = "/120/10101/0/0/12197"
    responses = {
        "/user/menu": (
            '<eta><menu><fub uri="/120/10101" name="Boiler">'
            f'<object uri="{uri}" name="Full load hours"/></fub></menu></eta>'
        ),
        f"/user/var/{uri}": (
            f'<eta><value unit="{unit}" strValue="1h 0m" scaleFactor="{scale_factor}"'
            f'{dec_places_attr} advTextOffset="0">{raw_value}</value></eta>'
        ),
    }
    api._http.get_text = AsyncMock(side_effect=responses.__getitem__)
    floats, switches, texts, writables, pending = {}, {}, {}, {}, {}

    await api.get_all_sensors(True, floats, switches, texts, writables, pending)

    (endpoint,) = floats.values()
    assert endpoint["url"] == uri
    assert endpoint["unit"] == "s"
    assert endpoint["value"] == pytest.approx(3600.1)
    assert endpoint["endpoint_type"] == endpoint_type
    assert endpoint["is_writable"] is False
    assert (switches, texts, writables, pending) == ({}, {}, {}, {})


@pytest.mark.asyncio
async def test_get_all_sensors_force_legacy_mode(load_fixture):
    """Test that force_legacy_mode forces use of v1.1 even with v1.2 API.

    This test verifies:
    - force_legacy_mode=True bypasses version check
    - Uses v1.1 implementation even when API version is 1.2+
    - is_correct_api_version is NOT called when force_legacy_mode=True
    """
    # Load fixtures
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    reference_values_v11 = load_fixture("api_assignment_reference_values_v11.json")

    # Setup mock session
    mock_session = AsyncMock(spec=ClientSession)

    # Create API instance with test host
    api = EtaAPI(mock_session, "192.168.0.25", 8080)

    # Mock is_correct_api_version to return True (v1.2+)
    # But it should NOT be called when force_legacy_mode=True
    version_check_called = []

    async def mock_is_correct_version():
        version_check_called.append(True)
        return True

    api.is_correct_api_version = mock_is_correct_version

    # Setup mock responses based on fixture data
    def create_mock_response(url_path: str):
        """Create a mock response for a given URL path."""
        response = AsyncMock()
        if url_path in api_endpoint_data:
            response.text = AsyncMock(return_value=api_endpoint_data[url_path])
        else:
            # Return error for unknown endpoints
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    # Mock the _get_request method to return fixture data
    async def mock_get_request(suffix):
        """Mock _get_request to return fixture data."""
        response = create_mock_response(suffix)
        return response

    api._http.get_request = mock_get_request

    # Initialize dictionaries
    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    # Execute with force_legacy_mode=True
    result = await api.get_all_sensors(
        True, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is False
    # Verify version check was NOT called (short-circuit evaluation)
    assert len(version_check_called) == 0, (
        "is_correct_api_version should not be called when force_legacy_mode=True"
    )

    # Verify that v1.1 behavior is used (switches use 1802/1803)
    # Check for v1.1 specific behavior - switches should exist
    assert len(switches_dict) > 0, "Should have switches (v1.1 behavior)"

    # Verify at least some expected v1.1 entries exist
    expected_switches = reference_values_v11.get("switches_dict", {})
    if expected_switches:
        # Check one switch has the v1.1 characteristics (on_value=1803, off_value=1802)
        for switch_key, switch_value in switches_dict.items():
            if "valid_values" in switch_value:
                assert switch_value["valid_values"].get("on_value") - 1 in [
                    1800,
                    1802,
                    1070,
                    950,
                ], "Should use v1.1 switch values (1803=on)"
                assert switch_value["valid_values"].get("off_value") in [
                    1800,
                    1802,
                    1070,
                    950,
                ], "Should use v1.1 switch values (1802=off)"
                break  # Just check one to verify v1.1 behavior


@pytest.mark.asyncio
async def test_is_correct_api_version_returns_true_for_v12():
    """Test that is_correct_api_version returns True for API version 1.2.

    This test verifies:
    - API version 1.2 is correctly identified as the minimum required version
    - Returns True when version equals 1.2
    - Correct endpoint /user/api is called
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock API response with version 1.2
    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="1.2"/>'
        "</eta>"
    )

    called_endpoints = []

    async def mock_get_request(suffix):
        called_endpoints.append(suffix)
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.is_correct_api_version()

    assert result is True, "API version 1.2 should return True"
    assert "/user/api" in called_endpoints, "Should call /user/api endpoint"


@pytest.mark.asyncio
async def test_is_correct_api_version_returns_true_for_higher_version():
    """Test that is_correct_api_version returns True for API versions higher than 1.2.

    This test verifies:
    - API versions greater than 1.2 are correctly identified
    - Returns True for version 1.3
    - Correct endpoint /user/api is called
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock API response with version 1.3
    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="1.3"/>'
        "</eta>"
    )

    called_endpoints = []

    async def mock_get_request(suffix):
        called_endpoints.append(suffix)
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.is_correct_api_version()

    assert result is True, "API version 1.3 should return True"
    assert "/user/api" in called_endpoints, "Should call /user/api endpoint"


@pytest.mark.asyncio
async def test_is_correct_api_version_returns_false_for_v11():
    """Test that is_correct_api_version returns False for API version 1.1.

    This test verifies:
    - API versions lower than 1.2 are correctly identified
    - Returns False for version 1.1
    - Correct endpoint /user/api is called
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock API response with version 1.1
    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="1.1"/>'
        "</eta>"
    )

    called_endpoints = []

    async def mock_get_request(suffix):
        called_endpoints.append(suffix)
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.is_correct_api_version()

    assert result is False, "API version 1.1 should return False"
    assert "/user/api" in called_endpoints, "Should call /user/api endpoint"


@pytest.mark.asyncio
async def test_is_correct_api_version_returns_false_for_v10():
    """Test that is_correct_api_version returns False for API version 1.0.

    This test verifies:
    - Old API versions (1.0) are correctly identified as not meeting requirements
    - Returns False for version 1.0
    - Correct endpoint /user/api is called
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock API response with version 1.0
    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="1.0"/>'
        "</eta>"
    )

    called_endpoints = []

    async def mock_get_request(suffix):
        called_endpoints.append(suffix)
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.is_correct_api_version()

    assert result is False, "API version 1.0 should return False"
    assert "/user/api" in called_endpoints, "Should call /user/api endpoint"


@pytest.mark.asyncio
async def test_is_correct_api_version_returns_true_for_v20():
    """Test that is_correct_api_version returns True for future API versions.

    This test verifies:
    - Future API versions (e.g., 2.0) are correctly identified as compatible
    - Returns True for version 2.0
    - Correct endpoint /user/api is called
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock API response with version 2.0
    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="2.0"/>'
        "</eta>"
    )

    called_endpoints = []

    async def mock_get_request(suffix):
        called_endpoints.append(suffix)
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.is_correct_api_version()

    assert result is True, "API version 2.0 should return True"
    assert "/user/api" in called_endpoints, "Should call /user/api endpoint"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_true_on_success():
    """Test that does_endpoint_exists returns True when the endpoint is accessible.

    This test verifies:
    - Returns True when get_menu() succeeds
    - No exceptions are raised
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock successful get_menu response
    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu></menu>"
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=menu_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is True, "Should return True when endpoint is accessible"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_false_on_timeout():
    """Test that does_endpoint_exists returns False when the request times out.

    This test verifies:
    - Returns False when asyncio.TimeoutError is raised
    - Exception is caught and handled gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock get_menu to raise TimeoutError
    async def mock_get_request(suffix):
        raise TimeoutError("Connection timeout")

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is False, "Should return False when request times out"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_false_on_client_error():
    """Test that does_endpoint_exists returns False on client errors.

    This test verifies:
    - Returns False when ClientError is raised (connection issues, etc.)
    - Exception is caught and handled gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock get_menu to raise ClientError
    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is False, "Should return False when ClientError is raised"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_false_on_http_error():
    """Test that does_endpoint_exists returns False on HTTP errors.

    This test verifies:
    - Returns False when ClientResponseError is raised (404, 500, etc.)
    - Exception is caught and handled gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock get_menu to raise ClientResponseError
    async def mock_get_request(suffix):
        raise ClientResponseError(
            request_info=AsyncMock(), history=(), status=404, message="Not Found"
        )

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is False, "Should return False when HTTP error occurs"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_false_on_generic_exception():
    """Test that does_endpoint_exists returns False on any generic exception.

    This test verifies:
    - Returns False when any Exception is raised
    - Exception is caught and handled gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock get_menu to raise a generic exception
    async def mock_get_request(suffix):
        raise ValueError("Unexpected error")

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is False, "Should return False when generic exception is raised"


@pytest.mark.asyncio
async def test_does_endpoint_exists_returns_false_on_connection_refused():
    """Test that does_endpoint_exists returns False when connection is refused.

    This test verifies:
    - Returns False when ConnectionRefusedError is raised
    - Exception is caught and handled gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Mock get_menu to raise ConnectionRefusedError
    async def mock_get_request(suffix):
        raise ConnectionRefusedError("Connection refused")

    api._http.get_request = mock_get_request

    result = await api.does_endpoint_exists()

    assert result is False, "Should return False when connection is refused"


@pytest.mark.asyncio
async def test_get_api_version_parses_correctly():
    """Test that get_api_version correctly parses the API version from response.

    This test verifies:
    - Version is extracted from the correct XML path
    - Version is returned as a packaging.version.Version object
    - Can be compared with other versions
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    api_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<api version="1.2"/>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=api_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_api_version()

    # Check it returns a Version object
    from packaging.version import Version

    assert isinstance(result, Version), "Should return a Version object"
    assert str(result) == "1.2", "Should parse version as 1.2"


@pytest.mark.asyncio
async def test_get_api_version_handles_exceptions():
    """Test that get_api_version handles exceptions from _get_request.

    This test verifies:
    - Exceptions from _get_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    with pytest.raises(ClientError):
        await api.get_api_version()


@pytest.mark.asyncio
async def test_get_data_returns_parsed_data(load_fixture):
    """Test that get_data returns correctly parsed sensor data.

    This test verifies:
    - Data is fetched from the correct endpoint
    - Response is parsed correctly
    - Returns tuple of (value, unit)
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    api_endpoint_data = load_fixture("api_endpoint_data.json")
    test_uri = "/120/10101/0/0/12197"
    expected_xml = api_endpoint_data[f"/user/var/{test_uri}"]

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=expected_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_data(test_uri)

    # Should return a tuple with value and unit
    assert isinstance(result, tuple), "Should return a tuple"
    assert len(result) == 2, "Should return (value, unit)"
    value, unit = result
    assert unit == "°C", "Should extract unit correctly"
    assert isinstance(value, (int, float)), "Value should be numeric"


@pytest.mark.asyncio
async def test_get_data_handles_exceptions():
    """Test that get_data handles exceptions from _get_request.

    This test verifies:
    - Exceptions from _get_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    with pytest.raises(ClientError):
        await api.get_data("/120/10101/0/0/12197")


@pytest.mark.asyncio
async def test_get_data_with_force_number_handling():
    """Test that get_data correctly handles force_number_handling parameter.

    This test verifies:
    - force_number_handling=True forces numeric parsing even for non-float units
    - Value is correctly scaled
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # Sensor with a custom unit that's not in float_sensor_units
    custom_unit_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12345" strValue="100" '
        'unit="CustomUnit" decPlaces="0" scaleFactor="10" advTextOffset="0">1000</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=custom_unit_xml)
        return response

    api._http.get_request = mock_get_request

    # Without force_number_handling, should return string
    value_str, unit_str = await api.get_data("/120/10101/0/0/12345")
    assert value_str == "100", "Should return string value when unit not in float list"
    assert unit_str == "CustomUnit"

    # With force_number_handling, should return scaled number
    value_num, unit_num = await api.get_data(
        "/120/10101/0/0/12345", force_number_handling=True
    )
    assert value_num == 100.0, (
        "Should return scaled numeric value with force_number_handling"
    )
    assert unit_num == "CustomUnit"


@pytest.mark.asyncio
async def test_get_data_with_force_string_handling():
    """Test that get_data correctly handles force_string_handling parameter.

    This test verifies:
    - force_string_handling=True returns string even for float units
    - Uses strValue instead of scaled numeric value
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    float_unit_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12197" strValue="20.5" '
        'unit="°C" decPlaces="1" scaleFactor="10" advTextOffset="0">205</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=float_unit_xml)
        return response

    api._http.get_request = mock_get_request

    # Without force_string_handling, should return scaled number
    value_num, unit_num = await api.get_data("/120/10101/0/0/12197")
    assert value_num == 20.5, "Should return scaled numeric value for float unit"
    assert unit_num == "°C"

    # With force_string_handling, should return string
    value_str, unit_str = await api.get_data(
        "/120/10101/0/0/12197", force_string_handling=True
    )
    assert value_str == "20.5", "Should return string value with force_string_handling"
    assert unit_str == "°C"


@pytest.mark.asyncio
async def test_get_data_float_endpoint_preserves_precision():
    """Test that get_data correctly handles floating-point raw values.

    This test verifies:
    - Endpoints with a float unit (m³) are parsed as numeric
    - The raw #text value is used directly (not strValue/decPlaces)
    - Floating-point precision in #text is preserved after scaling
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    float_endpoint_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">\n'
        ' <value advTextOffset="0" unit="m³" uri="/user/var//79/10531/0/0/2274"'
        ' strValue="11,2" scaleFactor="1" decPlaces="1">11.2365</value>\n'
        "</eta>\n"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=float_endpoint_xml)
        return response

    api._http.get_request = mock_get_request

    value, unit = await api.get_data("/79/10531/0/0/2274")

    assert unit == "m³"
    assert isinstance(value, float)
    assert value == pytest.approx(11.2365)


@pytest.mark.asyncio
async def test_get_all_data_fetches_multiple_sensors(load_fixture):
    """Test that get_all_data fetches data from multiple sensors in parallel.

    This test verifies:
    - Multiple sensors are queried in parallel
    - Results are returned as a dictionary
    - Each sensor's data is correctly mapped to its URI
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    api_endpoint_data = load_fixture("api_endpoint_data.json")

    async def mock_get_request(suffix):
        response = AsyncMock()
        if suffix in api_endpoint_data:
            response.text = AsyncMock(return_value=api_endpoint_data[suffix])
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    # Test with multiple sensors
    sensor_list = {
        "/120/10101/0/0/12197": {},
        "/120/10101/0/0/12080": {},
    }

    result = await api.get_all_data(sensor_list)

    # Should return a dictionary
    assert isinstance(result, dict), "Should return a dictionary"
    assert len(result) > 0, "Should have results"
    # Check that URIs are in the results
    for uri in sensor_list:
        if uri in result:
            assert isinstance(result[uri], (float, int, str)), (
                f"Result for {uri} should be a value"
            )


@pytest.mark.asyncio
async def test_get_all_data_handles_exceptions_gracefully():
    """Test that get_all_data handles exceptions for individual sensors.

    This test verifies:
    - Exceptions for individual sensors don't stop the entire fetch
    - Failed sensors are excluded from results
    - Successful sensors are still returned
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    call_count = 0

    async def mock_get_request(suffix):
        nonlocal call_count
        call_count += 1
        response = AsyncMock()
        if "12197" in suffix:
            # First sensor succeeds
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0">'
                '<value uri="/user/var/120/10101/0/0/12197" strValue="20" '
                'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">200</value>'
                "</eta>"
            )
        else:
            # Second sensor fails
            raise ClientError("Connection failed")
        return response

    api._http.get_request = mock_get_request

    sensor_list = {
        "/120/10101/0/0/12197": {},
        "/120/10101/0/0/99999": {},
    }

    result = await api.get_all_data(sensor_list)

    # Should have called both endpoints
    assert call_count == 2, "Should attempt to fetch from all sensors"
    # Should have result for successful sensor
    assert "/120/10101/0/0/12197" in result, "Should have result for successful sensor"
    # Should not have result for failed sensor
    assert "/120/10101/0/0/99999" not in result, (
        "Should not have result for failed sensor"
    )


@pytest.mark.asyncio
async def test_get_all_data_with_empty_sensor_list():
    """Test that get_all_data handles empty sensor list.

    This test verifies:
    - Returns empty dict when no sensors provided
    - No requests are made
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    call_count = 0

    async def mock_get_request(suffix):
        nonlocal call_count
        call_count += 1
        response = AsyncMock()
        response.text = AsyncMock(return_value="<eta></eta>")
        return response

    api._http.get_request = mock_get_request

    result = await api.get_all_data({})

    assert result == {}, "Should return empty dict for empty sensor list"
    assert call_count == 0, "Should not make any requests"


@pytest.mark.asyncio
async def test_get_all_data_when_all_sensors_fail():
    """Test that get_all_data handles all sensors failing.

    This test verifies:
    - Returns empty dict when all sensors raise exceptions
    - All sensors are attempted
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    call_count = 0

    async def mock_get_request(suffix):
        nonlocal call_count
        call_count += 1
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    sensor_list = {
        "/120/10101/0/0/12197": {},
        "/120/10101/0/0/12198": {},
        "/120/10101/0/0/12199": {},
    }

    result = await api.get_all_data(sensor_list)

    assert result == {}, "Should return empty dict when all sensors fail"
    assert call_count == 3, "Should attempt all sensors"


@pytest.mark.asyncio
async def test_get_all_data_passes_force_number_handling():
    """Test that get_all_data passes force_number_handling per sensor.

    This test verifies:
    - Sensors with force_number_handling=True return a numeric value even for custom units
    - Sensors without force_number_handling return a string for custom units
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    custom_unit_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12345" strValue="100" '
        'unit="CustomUnit" decPlaces="0" scaleFactor="10" advTextOffset="0">1000</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=custom_unit_xml)
        return response

    api._http.get_request = mock_get_request

    sensor_list = {
        "/120/10101/0/0/12345": {"force_number_handling": True},
        "/120/10101/0/0/12346": {},
    }

    result = await api.get_all_data(sensor_list)

    assert result["/120/10101/0/0/12345"] == 100.0, (
        "force_number_handling=True should return scaled numeric value"
    )
    assert result["/120/10101/0/0/12346"] == "100", (
        "Default should return string value for custom unit"
    )


@pytest.mark.asyncio
async def test_get_all_data_passes_force_string_handling():
    """Test that get_all_data passes force_string_handling per sensor.

    This test verifies:
    - Sensors with force_string_handling=True return a string even for float units
    - Sensors without force_string_handling return a numeric value for float units
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    float_unit_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12197" strValue="20.5" '
        'unit="°C" decPlaces="1" scaleFactor="10" advTextOffset="0">205</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=float_unit_xml)
        return response

    api._http.get_request = mock_get_request

    sensor_list = {
        "/120/10101/0/0/12197": {"force_string_handling": True},
        "/120/10101/0/0/12198": {},
    }

    result = await api.get_all_data(sensor_list)

    assert result["/120/10101/0/0/12197"] == "20.5", (
        "force_string_handling=True should return string value"
    )
    assert result["/120/10101/0/0/12198"] == 20.5, (
        "Default should return scaled numeric value for float unit"
    )


@pytest.mark.asyncio
async def test_get_menu_returns_menu_data(load_fixture):
    """Test that get_menu returns the menu structure.

    This test verifies:
    - Menu data is fetched
    - Returns the parsed menu structure
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    api_endpoint_data = load_fixture("api_endpoint_data.json")
    menu_xml = api_endpoint_data["/user/menu"]

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=menu_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_menu()

    # Should return parsed menu data
    assert result is not None, "Should return menu data"
    assert isinstance(result, dict), "Should return a dictionary"


@pytest.mark.asyncio
async def test_get_menu_handles_exceptions():
    """Test that get_menu handles exceptions from _get_request.

    This test verifies:
    - Exceptions from _get_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    with pytest.raises(ClientError):
        await api.get_menu()


@pytest.mark.asyncio
async def test_get_errors_returns_empty_list_when_no_errors():
    """Test that get_errors returns empty list when fub elements have no errors.

    This test verifies:
    - Fub elements without error children are handled correctly
    - Returns empty list when all fubs are empty
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # XML with fub elements but no error children
    errors_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<errors uri="/user/errors">'
        '<fub uri="/112/10021" name="Kessel"/>'
        '<fub uri="/112/10101" name="HK1"/>'
        "</errors>"
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=errors_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_errors()

    assert result == [], "Should return empty list when fubs have no errors"


@pytest.mark.parametrize(
    "errors_node",
    [
        '<errors uri="/user/errors"/>',
        '<errors uri="/user/errors"></errors>',
    ],
)
@pytest.mark.asyncio
async def test_get_errors_returns_empty_list_without_fub_elements(errors_node):
    """Test that get_errors returns an empty list if the errors node has no fub elements.

    Some ETA terminals return an empty errors node instead of a list of empty fubs.
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    errors_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        f"{errors_node}"
        "</eta>"
    )

    async def mock_get_request(suffix):
        assert suffix == "/user/errors"
        response = AsyncMock()
        response.text = AsyncMock(return_value=errors_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_errors()

    assert result == [], "Should return empty list when there are no fub elements"


@pytest.mark.asyncio
async def test_get_errors_returns_list_of_errors():
    """Test that get_errors returns a list of error objects.

    This test verifies:
    - Error data is parsed correctly from fub elements
    - Returns list of ETAError objects
    - Correctly handles the fub/error structure
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    # XML with errors - matching the actual API structure
    errors_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<errors uri="/user/errors">'
        '<fub uri="/112/10021" name="Kessel">'
        '<error msg="Flue gas sensor Interrupted" priority="Error" '
        'time="2011-06-29 12:47:50">Sensor or Cable broken or badly connected</error>'
        '<error msg="Water pressure too low 0,00 bar" priority="Error" '
        'time="2011-06-29 12:48:12">Top up heating water!</error>'
        "</fub>"
        '<fub uri="/112/10101" name="HK1"/>'
        "</errors>"
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=errors_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_errors()

    assert isinstance(result, list), "Should return a list"
    assert len(result) > 0, "Should have at least one error"
    assert len(result) == 2, "Should have two errors"


@pytest.mark.asyncio
async def test_get_errors_handles_exceptions():
    """Test that get_errors handles exceptions from _get_request.

    This test verifies:
    - Exceptions from _get_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    with pytest.raises(ClientError):
        await api.get_errors()


@pytest.mark.asyncio
async def test_get_switch_state_returns_integer():
    """Test that get_switch_state returns the switch state as an integer.

    This test verifies:
    - Switch state is fetched from correct endpoint
    - Returns integer value (like 1802 or 1803)
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    switch_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12080" strValue="Ein" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0">1803</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        response.text = AsyncMock(return_value=switch_xml)
        return response

    api._http.get_request = mock_get_request

    result = await api.get_switch_state("/120/10101/0/0/12080")

    assert isinstance(result, int), "Should return an integer"
    assert result == 1803, "Should return the switch state value"


@pytest.mark.asyncio
async def test_get_switch_state_handles_exceptions():
    """Test that get_switch_state handles exceptions from _get_request.

    This test verifies:
    - Exceptions from _get_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)

    async def mock_get_request(suffix):
        raise ClientError("Connection failed")

    api._http.get_request = mock_get_request

    with pytest.raises(ClientError):
        await api.get_switch_state("/120/10101/0/0/12080")


@pytest.mark.asyncio
async def test_set_switch_state_sends_correct_data():
    """Test that set_switch_state sends the correct data to the endpoint.

    This test verifies:
    - POST request is made to correct endpoint
    - Correct state value is sent
    - Returns True on success
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}
    posted_uri = None

    async def mock_post_request(suffix, data):
        nonlocal posted_uri, posted_data
        posted_uri = suffix
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.set_switch_state("/120/10101/0/0/12080", 1803)

    assert result is True, "Should return True on success"
    assert posted_uri == "/user/var//120/10101/0/0/12080", "Should post to correct URI"
    assert posted_data == {"value": 1803}, "Should send correct data"


@pytest.mark.asyncio
async def test_write_endpoint_with_value_only():
    """Test that write_endpoint sends only value when specified.

    This test verifies:
    - POST request is made with value parameter
    - Other parameters are not included when not specified
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}
    posted_uri = None

    async def mock_post_request(suffix, data):
        nonlocal posted_uri, posted_data
        posted_uri = suffix
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint("/120/10101/0/0/12132", value=300)

    assert result is True, "Should return True on success"
    assert posted_uri == "/user/var//120/10101/0/0/12132", "Should post to correct URI"
    assert posted_data == {"value": 300}, "Should send only value"
    assert "begin" not in posted_data, "Should not include begin parameter"
    assert "end" not in posted_data, "Should not include end parameter"


@pytest.mark.asyncio
async def test_write_endpoint_with_all_parameters():
    """Test that write_endpoint sends all parameters when specified.

    This test verifies:
    - POST request includes value, begin, and end when provided
    - All parameters are correctly formatted
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}
    posted_uri = None

    async def mock_post_request(suffix, data):
        nonlocal posted_uri, posted_data
        posted_uri = suffix
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint(
        "/120/10101/0/0/12132", value=300, begin="08:00", end="18:00"
    )

    assert result is True, "Should return True on success"
    assert posted_uri == "/user/var//120/10101/0/0/12132", "Should post to correct URI"
    assert posted_data == {"value": 300, "begin": "08:00", "end": "18:00"}, (
        "Should send all parameters"
    )


@pytest.mark.asyncio
async def test_write_endpoint_with_begin_and_end_only():
    """Test that write_endpoint can send begin/end without value.

    This test verifies:
    - POST request can be made with only begin and end parameters
    - Value parameter is not required
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}
    posted_uri = None

    async def mock_post_request(suffix, data):
        nonlocal posted_uri, posted_data
        posted_uri = suffix
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint(
        "/120/10101/0/0/12132", begin="08:00", end="18:00"
    )

    assert result is True, "Should return True on success"
    assert posted_data == {"begin": "08:00", "end": "18:00"}, (
        "Should send begin and end only"
    )
    assert "value" not in posted_data, "Should not include value parameter"


@pytest.mark.asyncio
async def test_set_switch_state_returns_false_on_failure():
    """Test that set_switch_state returns False when API returns non-success response.

    This test verifies:
    - Returns False when response doesn't contain success element
    - Handles failure gracefully without raising exception
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    async def mock_post_request(suffix, data):
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><value>1802</value></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.set_switch_state("/120/10101/0/0/12080", 1803)

    assert result is False, "Should return False when response doesn't contain success"


@pytest.mark.asyncio
async def test_set_switch_state_handles_exceptions():
    """Test that set_switch_state handles exceptions from _post_request.

    This test verifies:
    - Exceptions from _post_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    async def mock_post_request(suffix, data):
        raise ClientError("Connection failed")

    api._http.post_request = mock_post_request

    # Should raise the exception
    with pytest.raises(ClientError):
        await api.set_switch_state("/120/10101/0/0/12080", 1803)


@pytest.mark.asyncio
async def test_set_switch_state_with_off_state():
    """Test that set_switch_state works with off state (1802).

    This test verifies:
    - Can set switch to off state
    - Correctly sends value 1802
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}

    async def mock_post_request(suffix, data):
        nonlocal posted_data
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success uri="/user/var/120/10101/0/0/12080"/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.set_switch_state("/120/10101/0/0/12080", 1802)

    assert result is True, "Should return True on success"
    assert posted_data == {"value": 1802}, "Should send off state value (1802)"


@pytest.mark.asyncio
async def test_write_endpoint_returns_false_on_error_response():
    """Test that write_endpoint returns False when API returns error.

    This test verifies:
    - Returns False when response contains error element
    - Error is logged appropriately
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    async def mock_post_request(suffix, data):
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?>'
            '<eta version="1.0"><error>Invalid value</error></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint("/120/10101/0/0/12132", value=9999)

    assert result is False, "Should return False when API returns error"


@pytest.mark.asyncio
async def test_write_endpoint_returns_false_on_invalid_response():
    """Test that write_endpoint returns False when response has neither success nor error.

    This test verifies:
    - Returns False when response is invalid/unexpected
    - Handles unexpected responses gracefully
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    async def mock_post_request(suffix, data):
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?>'
            '<eta version="1.0"><unknown>response</unknown></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint("/120/10101/0/0/12132", value=300)

    assert result is False, "Should return False when response is invalid"


@pytest.mark.asyncio
async def test_write_endpoint_handles_exceptions():
    """Test that write_endpoint handles exceptions from _post_request.

    This test verifies:
    - Exceptions from _post_request propagate to caller
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    async def mock_post_request(suffix, data):
        raise ClientError("Connection failed")

    api._http.post_request = mock_post_request

    # Should raise the exception
    with pytest.raises(ClientError):
        await api.write_endpoint("/120/10101/0/0/12132", value=300)


@pytest.mark.asyncio
async def test_write_endpoint_with_empty_payload():
    """Test that write_endpoint handles empty payload (all params None).

    This test verifies:
    - Can be called with all parameters as None
    - Sends empty payload to API
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, read_only=False)

    posted_data = {}

    async def mock_post_request(suffix, data):
        nonlocal posted_data
        posted_data = data
        response = AsyncMock()
        response.text = AsyncMock(
            return_value='<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><success uri="/user/var/120/10101/0/0/12132"/></eta>'
        )
        return response

    api._http.post_request = mock_post_request

    result = await api.write_endpoint("/120/10101/0/0/12132")

    assert result is True, "Should return True on success"
    assert posted_data == {}, "Should send empty payload when no parameters provided"


@pytest.mark.asyncio
async def test_get_all_switch_states_handles_exceptions():
    """Test that get_all_switch_states maps results and keeps exceptions per endpoint."""
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080, max_concurrent_requests=2)

    async def mock_get_switch_state(uri):
        if uri.endswith("/ok"):
            return 1803
        raise RuntimeError("switch read failed")

    api.get_switch_state = mock_get_switch_state

    results = await api.get_all_switch_states(["/120/1/ok", "/120/1/fail"])

    assert results["/120/1/ok"] == 1803
    assert isinstance(results["/120/1/fail"], RuntimeError)


@pytest.mark.asyncio
async def test_api_client_get_request_calls_correct_url():
    """Test that get_request builds the correct URL and calls session.get.

    This test verifies:
    - The host and port are combined with the suffix into a full URL
    - session.get is called with that URL
    """
    mock_session = AsyncMock(spec=ClientSession)
    mock_response = AsyncMock()
    mock_session.get = AsyncMock(return_value=mock_response)

    client = APIClient(mock_session, "192.168.0.1", 8080)
    result = await client.get_request("/user/menu")

    mock_session.get.assert_called_once_with(
        "http://192.168.0.1:8080/user/menu",
        timeout=ClientTimeout(total=60, sock_connect=10),
    )
    assert result is mock_response


@pytest.mark.asyncio
async def test_api_client_get_request_times_out_after_30_seconds():
    """Every request but the menu times out after 30 s, connecting after 10 s."""
    mock_session = AsyncMock(spec=ClientSession)
    mock_session.get = AsyncMock(return_value=AsyncMock())

    client = APIClient(mock_session, "192.168.0.1", 8080)
    await client.get_request("/user/var//120/10101/0/0/12080")

    assert mock_session.get.call_args.kwargs == {
        "timeout": ClientTimeout(total=30, sock_connect=10)
    }


@pytest.mark.asyncio
async def test_api_client_post_request_calls_correct_url_and_data():
    """Test that post_request builds the correct URL and calls session.post with data.

    This test verifies:
    - The host and port are combined with the suffix into a full URL
    - session.post is called with that URL and the provided data dict
    """
    mock_session = AsyncMock(spec=ClientSession)
    mock_response = AsyncMock()
    mock_session.post = AsyncMock(return_value=mock_response)

    client = APIClient(mock_session, "192.168.0.1", 8080)
    payload = {"value": 1803}
    result = await client.post_request("/user/var//120/10101/0/0/12080", payload)

    mock_session.post.assert_called_once_with(
        "http://192.168.0.1:8080/user/var//120/10101/0/0/12080",
        data=payload,
        timeout=ClientTimeout(total=30, sock_connect=10),
    )
    assert result is mock_response


@pytest.mark.asyncio
async def test_api_client_get_request_enforces_semaphore_limit():
    """Test that get_request enforces the semaphore concurrency limit.

    This test verifies:
    - No more than max_concurrent_requests session.get calls run simultaneously
    - All requests are eventually completed
    """
    max_concurrent = 3
    current_concurrent = 0
    observed_max = 0

    mock_session = AsyncMock(spec=ClientSession)

    async def slow_get(url, **kwargs):
        nonlocal current_concurrent, observed_max
        current_concurrent += 1
        observed_max = max(observed_max, current_concurrent)
        await asyncio.sleep(0.02)
        current_concurrent -= 1
        return AsyncMock()

    mock_session.get = slow_get

    client = APIClient(
        mock_session, "192.168.0.1", 8080, max_concurrent_requests=max_concurrent
    )

    tasks = [client.get_request(f"/user/var/{i}") for i in range(max_concurrent * 2)]
    await asyncio.gather(*tasks)

    assert observed_max <= max_concurrent, (
        f"Expected at most {max_concurrent} concurrent GET requests, got {observed_max}"
    )
    assert observed_max > 1, "Should have some concurrency"


@pytest.mark.asyncio
async def test_api_client_post_request_enforces_semaphore_limit():
    """Test that post_request enforces the semaphore concurrency limit.

    This test verifies:
    - No more than max_concurrent_requests session.post calls run simultaneously
    - All requests are eventually completed
    """
    max_concurrent = 3
    current_concurrent = 0
    observed_max = 0

    mock_session = AsyncMock(spec=ClientSession)

    async def slow_post(url, **kwargs):
        nonlocal current_concurrent, observed_max
        current_concurrent += 1
        observed_max = max(observed_max, current_concurrent)
        await asyncio.sleep(0.02)
        current_concurrent -= 1
        return AsyncMock()

    mock_session.post = slow_post

    client = APIClient(
        mock_session, "192.168.0.1", 8080, max_concurrent_requests=max_concurrent
    )

    tasks = [
        client.post_request(f"/user/var/{i}", {"value": i})
        for i in range(max_concurrent * 2)
    ]
    await asyncio.gather(*tasks)

    assert observed_max <= max_concurrent, (
        f"Expected at most {max_concurrent} concurrent POST requests, got {observed_max}"
    )
    assert observed_max > 1, "Should have some concurrency"


@pytest.mark.asyncio
async def test_api_client_get_and_post_share_semaphore():
    """Test that get_request and post_request share the same semaphore.

    This test verifies:
    - Mixed GET and POST requests are counted together against the limit
    - The combined concurrency never exceeds max_concurrent_requests
    """
    max_concurrent = 3
    current_concurrent = 0
    observed_max = 0

    mock_session = AsyncMock(spec=ClientSession)

    async def slow_get(url, **kwargs):
        nonlocal current_concurrent, observed_max
        current_concurrent += 1
        observed_max = max(observed_max, current_concurrent)
        await asyncio.sleep(0.02)
        current_concurrent -= 1
        return AsyncMock()

    async def slow_post(url, **kwargs):
        nonlocal current_concurrent, observed_max
        current_concurrent += 1
        observed_max = max(observed_max, current_concurrent)
        await asyncio.sleep(0.02)
        current_concurrent -= 1
        return AsyncMock()

    mock_session.get = slow_get
    mock_session.post = slow_post

    client = APIClient(
        mock_session, "192.168.0.1", 8080, max_concurrent_requests=max_concurrent
    )

    tasks = [client.get_request(f"/user/var/{i}") for i in range(max_concurrent)] + [
        client.post_request(f"/user/var/{i}", {"value": i})
        for i in range(max_concurrent)
    ]
    await asyncio.gather(*tasks)

    assert observed_max <= max_concurrent, (
        f"Mixed GET/POST should share the semaphore: expected <= {max_concurrent}, got {observed_max}"
    )


@pytest.mark.asyncio
async def test_get_all_sensors_v12_non_writable_custom_unit_nodes():
    """Test that v1.2 nodes with isWritable=0 and custom time-related units are detected correctly.

    This test verifies:
    - Nodes with unit resolving to CUSTOM_UNIT_TIMESLOT are placed in text_dict
    - Nodes with unit resolving to CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE are placed in text_dict
    - Nodes with unit resolving to CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT are placed in text_dict
    - None of these non-writable nodes appear in writable_dict
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)

    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10101" name="HK">'
        '<object uri="/120/10101/0/0/12001" name="TimeslotSensor"/>'
        '<object uri="/120/10101/0/0/12002" name="TimeslotTempSensor"/>'
        '<object uri="/120/10101/0/0/12003" name="MinutesMidnight"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    # TIMESLOT sensor: type=TIMESLOT, unit="", isWritable=0
    # validValues min/max encode the 15-minute quarter-hour slots (0..96)
    varinfo_timeslot = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo//120/10101/0/0/12001">'
        '<variable uri="120/10101/0/0/12001" name="Zeitfenster 1" '
        'fullName="Heizzeiten &gt; Montag &gt; Zeitfenster 1" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0" isWritable="0">'
        "<type>TIMESLOT</type>"
        "<validValues>"
        '<min unit="" strValue="00:00 - 00:00"><begin>0</begin><end>0</end></min>'
        '<def unit="" strValue="00:00 - 24:00"><begin>0</begin><end>96</end></def>'
        '<max unit="" strValue="24:00 - 24:00"><begin>96</begin><end>96</end></max>'
        "</validValues>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )

    # var: unit="" means parse_data returns strValue as-is
    var_timeslot = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12001" strValue="15:00 - 22:00" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0">0</value>'
        "</eta>"
    )

    # TIMESLOT_PLUS_TEMPERATURE sensor: type=TIMESLOT, unit="°C", isWritable=0
    # validValues additionally carry a temperature <value> per slot boundary
    varinfo_timeslot_temp = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo//120/10101/0/0/12002">'
        '<variable uri="120/10101/0/0/12002" name="Zeitfenster 1" '
        'fullName="Ladezeiten &gt; Montag &gt; Zeitfenster 1" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0" isWritable="0">'
        "<type>TIMESLOT</type>"
        "<validValues>"
        '<min unit="°C" strValue="00:00 - 00:00 0"><begin>0</begin><end>0</end><value>0</value></min>'
        '<def unit="°C" strValue="00:00 - 24:00 55"><begin>0</begin><end>96</end><value>550</value></def>'
        '<max unit="°C" strValue="24:00 - 24:00 90"><begin>96</begin><end>96</end><value>900</value></max>'
        "</validValues>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )

    # var: unit="°C" is in FLOAT_SENSOR_UNITS so parse_data returns a float,
    # but _parse_unit uses var_raw["@strValue"] for TIMESLOT detection
    var_timeslot_temp = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12002" strValue="15:30 - 18:00 55" '
        'unit="°C" decPlaces="0" scaleFactor="10" advTextOffset="0">155</value>'
        "</eta>"
    )

    # MINUTES_SINCE_MIDNIGHT sensor: type=DEFAULT, unit="", isWritable=0
    # validValues are plain numeric min/max (0..1439 minutes)
    varinfo_minutes = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo//120/10101/0/0/12003">'
        '<variable uri="120/10101/0/0/12003" name="Ruhezeit" '
        'fullName="Einstellungen &gt; Ruhezeit" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0" isWritable="0">'
        "<type>DEFAULT</type>"
        "<validValues>"
        '<min unit="" strValue="0">0</min>'
        '<def unit="" strValue="0">0</def>'
        '<max unit="" strValue="1439">1439</max>'
        "</validValues>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )

    # var: unit="" means parse_data returns strValue="21:00";
    # str("21:00").isnumeric() is False so _parse_unit falls through to the
    # _is_valid_time check, which matches HH:MM → CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT
    var_minutes = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value uri="/user/var/120/10101/0/0/12003" strValue="21:00" '
        'unit="" decPlaces="0" scaleFactor="1" advTextOffset="0">1260</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        if "/user/menu" in suffix:
            response.text = AsyncMock(return_value=menu_xml)
        elif "12001" in suffix and "/user/varinfo" in suffix:
            response.text = AsyncMock(return_value=varinfo_timeslot)
        elif "12001" in suffix:
            response.text = AsyncMock(return_value=var_timeslot)
        elif "12002" in suffix and "/user/varinfo" in suffix:
            response.text = AsyncMock(return_value=varinfo_timeslot_temp)
        elif "12002" in suffix:
            response.text = AsyncMock(return_value=var_timeslot_temp)
        elif "12003" in suffix and "/user/varinfo" in suffix:
            response.text = AsyncMock(return_value=varinfo_minutes)
        elif "12003" in suffix:
            response.text = AsyncMock(return_value=var_minutes)
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is True  # v12 path was used

    # isWritable=0 means none of the three sensors should be registered as writable
    assert len(writable_dict) == 0, (
        f"Non-writable sensors must not appear in writable_dict, got: {list(writable_dict)}"
    )

    # All three should be detected and placed in text_dict
    assert len(text_dict) == 3, (
        f"Expected 3 custom-unit text sensors, got {len(text_dict)}: {list(text_dict)}"
    )

    units_in_text_dict = {entry["unit"] for entry in text_dict.values()}
    assert CUSTOM_UNIT_TIMESLOT in units_in_text_dict, (
        "TIMESLOT sensor should be detected and placed in text_dict"
    )
    assert CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE in units_in_text_dict, (
        "TIMESLOT_PLUS_TEMPERATURE sensor should be detected and placed in text_dict"
    )
    assert CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT in units_in_text_dict, (
        "MINUTES_SINCE_MIDNIGHT sensor should be detected and placed in text_dict"
    )


@pytest.mark.asyncio
async def test_get_all_sensors_v12_timeslot_with_decimal_temperature():
    """Test that timeslots with a decimal temperature (e.g. `23,5`) are detected.

    The ETA API formats the temperature of a timeslot with a decimal comma if the
    endpoint has decPlaces > 0. Such endpoints must be detected as writable
    CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE sensors, and not as read-only °C float sensors.
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)

    uri = "/120/10101/12113/0/1086"
    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10101" name="HK">'
        f'<object uri="{uri}" name="Zeitfenster 1"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    # Real-world response, taken from a plant with decPlaces=1
    varinfo_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo//120/10101/12113/0/1086">'
        '<variable advTextOffset="0" unit="°C" uri="120/10101/12113/0/1086" '
        'isWritable="1" scaleFactor="10" name="Zeitfenster 1" '
        'fullName="Heizkreis &gt; Heizzeiten &gt; Dienstag &gt; Zeitfenster 1" decPlaces="1">'
        "<type>TIMESLOT</type>"
        "<validValues>"
        '<min unit="°C" strValue="00:00 - 00:00 0,0"><begin>0</begin><end>0</end><value>0</value></min>'
        '<def unit="°C" strValue="00:00 - 24:00 21,0"><begin>0</begin><end>96</end><value>210</value></def>'
        '<max unit="°C" strValue="24:00 - 24:00 80,0"><begin>96</begin><end>96</end><value>800</value></max>'
        "</validValues>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )
    var_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value advTextOffset="0" unit="°C" uri="/user/var//120/10101/12113/0/1086" '
        'strValue="06:00 - 22:00 23,5" scaleFactor="10" decPlaces="1">0</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        if suffix == "/user/menu":
            response.text = AsyncMock(return_value=menu_xml)
        elif suffix == f"/user/varinfo/{uri}":
            response.text = AsyncMock(return_value=varinfo_xml)
        elif suffix == f"/user/var/{uri}":
            response.text = AsyncMock(return_value=var_xml)
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is True  # v12 path was used

    # Must not be misdetected as a read-only °C float sensor
    assert len(float_dict) == 0, (
        f"Timeslot must not be detected as float sensor, got: {list(float_dict)}"
    )

    assert len(text_dict) == 1, f"Expected 1 text sensor, got: {list(text_dict)}"
    sensor = next(iter(text_dict.values()))
    assert sensor["url"] == uri
    assert sensor["unit"] == CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
    assert sensor["value"] == "06:00 - 22:00 23,5"

    assert len(writable_dict) == 1, (
        f"Expected 1 writable sensor, got: {list(writable_dict)}"
    )
    writable = next(iter(writable_dict.values()))
    assert writable["url"] == uri
    assert writable["unit"] == CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE
    assert writable["valid_values"] == {
        "scaled_min_value": 0.0,
        "scaled_max_value": 80.0,
        "scale_factor": 10,
        "dec_places": 1,
    }


@pytest.mark.parametrize(
    ("min_value", "min_str", "max_value", "max_str"),
    [
        (0, "00:00", 1439, "23:59"),  # full day
        (0, "00:00", 1200, "20:00"),  # Solar > Startfunktion > Beginn
        (360, "06:00", 1440, "24:00"),  # Solar > Startfunktion > Ende
        (0, "00:00", 1440, "24:00"),  # Pelletsbehälter > Saugzeitpunkt
    ],
)
@pytest.mark.asyncio
async def test_get_all_sensors_v12_minutes_since_midnight_with_custom_range(
    min_value, min_str, max_value, max_str, caplog
):
    """Test that writable time endpoints with any min/max range are detected as writable.

    Not all time endpoints cover the full day (0..1439 minutes). Some have a
    restricted range, or use 1440 (24:00) as maximum. These endpoints must still
    be detected as writable CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT sensors with their
    actual range as valid values.
    """
    mock_session = AsyncMock(spec=ClientSession)
    api = EtaAPI(mock_session, "192.168.0.1", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)

    uri = "/120/10221/0/0/12643"
    menu_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        "<menu>"
        '<fub uri="/120/10221" name="Solar">'
        f'<object uri="{uri}" name="Ende"/>'
        "</fub>"
        "</menu>"
        "</eta>"
    )

    # Based on a real-world response of Solar > Startfunktion > Ende
    varinfo_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<varInfo uri="/user/varinfo//120/10221/0/0/12643">'
        '<variable unit="" uri="120/10221/0/0/12643" '
        'fullName="Solaranlage &gt; Startfunktion &gt; Ende" isWritable="1" '
        'advTextOffset="0" name="Ende" scaleFactor="1" decPlaces="0">'
        "<type>DEFAULT</type>"
        "<validValues>"
        f'<min unit="" strValue="{min_str}">{min_value}</min>'
        '<def unit="" strValue="08:00">480</def>'
        f'<max unit="" strValue="{max_str}">{max_value}</max>'
        "</validValues>"
        "</variable>"
        "</varInfo>"
        "</eta>"
    )
    var_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">'
        '<value unit="" uri="/user/var//120/10221/0/0/12643" advTextOffset="0" '
        'strValue="08:00" scaleFactor="1" decPlaces="0">480</value>'
        "</eta>"
    )

    async def mock_get_request(suffix):
        response = AsyncMock()
        if suffix == "/user/menu":
            response.text = AsyncMock(return_value=menu_xml)
        elif suffix == f"/user/varinfo/{uri}":
            response.text = AsyncMock(return_value=varinfo_xml)
        elif suffix == f"/user/var/{uri}":
            response.text = AsyncMock(return_value=var_xml)
        else:
            response.text = AsyncMock(
                return_value='<?xml version="1.0" encoding="utf-8"?>'
                '<eta version="1.0"><error>Not found</error></eta>'
            )
        return response

    api._http.get_request = mock_get_request

    float_dict = {}
    switches_dict = {}
    text_dict = {}
    writable_dict = {}

    result = await api.get_all_sensors(
        False, float_dict, switches_dict, text_dict, writable_dict, {}
    )

    assert result is True  # v12 path was used

    assert len(writable_dict) == 1, (
        f"Expected 1 writable sensor, got: {list(writable_dict)}"
    )
    writable = next(iter(writable_dict.values()))
    assert writable["url"] == uri
    assert writable["unit"] == CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT
    assert writable["valid_values"] == {
        "scaled_min_value": float(min_value),
        "scaled_max_value": float(max_value),
        "scale_factor": 1,
        "dec_places": 0,
    }

    # The read-only variant is still detected as text sensor
    assert len(text_dict) == 1, f"Expected 1 text sensor, got: {list(text_dict)}"
    assert next(iter(text_dict.values()))["unit"] == CUSTOM_UNIT_MINUTES_SINCE_MIDNIGHT

    assert "Invalid validValues" not in caplog.text


@pytest.mark.parametrize(
    ("value", "expected_unit"),
    [
        ("06:00 - 22:00", CUSTOM_UNIT_TIMESLOT),
        ("06:00 - 22:00 23", CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE),
        ("06:00 - 22:00 23,5", CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE),
        ("00:00 - 24:00 0,0", CUSTOM_UNIT_TIMESLOT_PLUS_TEMPERATURE),
        ("06:00 - 22:00 abc", None),
        ("06:00 - 22:00 23,5,1", None),
    ],
)
def test_try_parse_timeslot_optional_value(value, expected_unit, caplog):
    """Test the detection of the optional (decimal) temperature of timeslots."""
    discovery = SensorDiscoveryV12(APIClient(AsyncMock(spec=ClientSession), "h", 1))

    assert discovery._try_parse_timeslot(value, "/120/10101/0/0/1") == expected_unit

    has_warning = any(
        "Invalid optional number in timeslot" in record.getMessage()
        for record in caplog.records
    )
    assert has_warning == (expected_unit is None)


@pytest.mark.parametrize("value", ["-", "06:00 -"])
def test_try_parse_timeslot_without_end_time(value):
    """V1.2 timeslot detection rejects incomplete ranges."""
    discovery = SensorDiscoveryV12(APIClient(AsyncMock(spec=ClientSession), "h", 1))

    assert discovery._try_parse_timeslot(value, "/120/10101/0/0/1") is None


def _raw_response(text: str):
    response = AsyncMock()
    response.text = AsyncMock(return_value=text)
    return response


@pytest.mark.asyncio
async def test_get_all_raw_responses_matches_fixture(load_fixture):
    """All fixture endpoints are requested and returned with their raw text."""
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    requested: list[str] = []

    async def mock_get_request(suffix):
        requested.append(suffix)
        if suffix == "/user/api":
            return _raw_response('<eta><api version="1.2"/></eta>')
        return _raw_response(api_endpoint_data[suffix])

    api._http.get_request = mock_get_request
    progress: list[float | None] = []

    result = await api.get_all_raw_responses(
        progress_callback=lambda _msg, value: progress.append(value)
    )

    assert result.pop("/user/api") == '<eta><api version="1.2"/></eta>'
    assert result == api_endpoint_data
    assert len(requested) == len(set(requested))
    assert progress[-1] == 1.0
    assert len(progress) <= 11


@pytest.mark.asyncio
async def test_get_all_raw_responses_stores_placeholder_for_failed_requests(
    load_fixture, caplog
):
    """Requests which still fail after the retries get a placeholder; a warning is logged."""
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    failing = next(key for key in api_endpoint_data if key.startswith("/user/var/"))
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    attempts: list[str] = []

    async def mock_get_request(suffix):
        if suffix in (failing, "/user/api"):
            attempts.append(suffix)
            raise TimeoutError
        return _raw_response(api_endpoint_data[suffix])

    api._http.get_request = mock_get_request

    result = await api.get_all_raw_responses(retry_rounds=2, retry_delay=0)

    # first try and two retry rounds
    assert attempts.count(failing) == 3
    assert attempts.count("/user/api") == 3
    # /user/api is no menu endpoint and is left out
    assert "/user/api" not in result
    assert result[failing] == failed_raw_response(failing, TimeoutError())
    assert is_failed_raw_response(result[failing])
    assert f'{FAILED_RAW_RESPONSE_ATTRIBUTE}="TimeoutError"' in result[failing]
    assert result.keys() == api_endpoint_data.keys()
    assert not any(
        is_failed_raw_response(text)
        for suffix, text in result.items()
        if suffix != failing
    )
    warnings = [
        r
        for r in caplog.records
        if r.name == api_module.__name__ and r.levelname == "WARNING"
    ]
    assert len(warnings) == 1
    assert "2 of" in warnings[0].getMessage()
    assert "TimeoutError: 2" in warnings[0].getMessage()


@pytest.mark.asyncio
async def test_get_all_raw_responses_retries_failed_requests(load_fixture, caplog):
    """Requests which fail only temporarily are read in a retry round."""
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    failing = {
        key
        for index, key in enumerate(api_endpoint_data)
        if key != "/user/menu" and index % 3 == 0
    } | {"/user/api"}
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    attempts: list[str] = []

    async def mock_get_request(suffix):
        attempts.append(suffix)
        if suffix in failing and attempts.count(suffix) == 1:
            raise ClientError("terminal unreachable")
        if suffix == "/user/api":
            return _raw_response(API_XML.format("1.2"))
        return _raw_response(api_endpoint_data[suffix])

    api._http.get_request = mock_get_request

    result = await api.get_all_raw_responses(retry_delay=0)

    assert result.pop("/user/api") == API_XML.format("1.2")
    assert result == api_endpoint_data
    # every failed request was retried exactly once
    assert sorted(attempts) == sorted([*api_endpoint_data, "/user/api", *failing])
    assert not [
        r
        for r in caplog.records
        if r.name == api_module.__name__ and r.levelname == "WARNING"
    ]


@pytest.mark.asyncio
async def test_get_all_raw_responses_retry_times_out(load_fixture, monkeypatch):
    """A retried request which hangs is stopped by the retry timeout."""
    monkeypatch.setattr(retry_module, "RETRY_TIMEOUT", 0.01)
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    failing = next(key for key in api_endpoint_data if key.startswith("/user/varinfo/"))
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    attempts: list[str] = []

    async def mock_get_request(suffix):
        if suffix == failing:
            attempts.append(suffix)
            if len(attempts) == 1:
                raise ClientError("boom")
            await asyncio.sleep(10)
        if suffix == "/user/api":
            return _raw_response(API_XML.format("1.2"))
        return _raw_response(api_endpoint_data[suffix])

    api._http.get_request = mock_get_request

    result = await api.get_all_raw_responses(retry_rounds=1, retry_delay=0)

    assert len(attempts) == 2
    # the last error is stored
    assert f'{FAILED_RAW_RESPONSE_ATTRIBUTE}="TimeoutError"' in result[failing]


@pytest.mark.asyncio
async def test_get_all_raw_responses_retry_round_gives_up(load_fixture, monkeypatch):
    """A retry round stops after too many failures in a row."""
    monkeypatch.setattr(retry_module, "RETRY_MAX_CONSECUTIVE_FAILURES", 3)
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    requests: list[str] = []

    async def mock_get_request(suffix):
        if suffix == "/user/menu":
            return _raw_response(api_endpoint_data[suffix])
        requests.append(suffix)
        raise ClientError("terminal unreachable")

    api._http.get_request = mock_get_request

    result = await api.get_all_raw_responses(retry_rounds=2, retry_delay=0)
    retries = len(requests) - len(set(requests))

    # two rounds of three retries each instead of all failed requests
    assert retries == 6
    assert len(result) == len(api_endpoint_data)
    assert all(
        is_failed_raw_response(text)
        for suffix, text in result.items()
        if suffix != "/user/menu"
    )


@pytest.mark.parametrize("api_version", ["1.2", "1.1"])
@pytest.mark.asyncio
async def test_failed_raw_responses_work_as_fixture(load_fixture, api_version):
    """A fixture with placeholders discovers the same as one with error answers.

    The placeholders must behave like any other error answer of the terminal
    when collected raw data are used as a test fixture.
    """
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    replaced = [
        key
        for index, key in enumerate(api_endpoint_data)
        if key != "/user/menu" and index % 7 == 0
    ]
    assert any(key.startswith("/user/var/") for key in replaced)
    assert any(key.startswith("/user/varinfo/") for key in replaced)
    error_xml = '<?xml version="1.0" encoding="utf-8"?><eta version="1.0"><error>Not found</error></eta>'
    with_placeholders = {
        **api_endpoint_data,
        **{key: failed_raw_response(key, TimeoutError()) for key in replaced},
    }
    with_errors = {**api_endpoint_data, **dict.fromkeys(replaced, error_xml)}

    async def discover(fixture: dict) -> tuple[bool, list[dict]]:
        dicts: list[dict] = [{}, {}, {}, {}, {}]
        api = _fixture_api(fixture, api_version, [])
        is_new_api = await api.get_all_sensors(False, *dicts)
        return is_new_api, dicts

    is_new_api, dicts = await discover(with_placeholders)

    assert is_new_api is (api_version == "1.2")
    assert sum(len(d) for d in dicts) > 0
    assert (is_new_api, dicts) == await discover(with_errors)


@pytest.mark.asyncio
async def test_get_all_raw_responses_menu_failure_propagates():
    """Without the menu nothing can be collected."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    api._http.get_request = AsyncMock(side_effect=ClientError("boom"))

    with pytest.raises(ClientError):
        await api.get_all_raw_responses()


@pytest.mark.asyncio
async def test_get_all_raw_responses_cancel_cancels_all_requests(load_fixture):
    """Cancelling the collection cancels all running and queued requests."""
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    api = EtaAPI(
        AsyncMock(spec=ClientSession),
        "192.168.0.25",
        8080,
        request_semaphore=asyncio.Semaphore(2),
    )
    sent: list[str] = []
    cancelled: list[str] = []
    blocker = asyncio.Event()

    async def mock_session_get(url, **_kwargs):
        suffix = url.removeprefix("http://192.168.0.25:8080")
        if suffix in ("/user/menu", "/user/api"):
            return _raw_response(api_endpoint_data.get(suffix, "<eta/>"))
        sent.append(suffix)
        try:
            await blocker.wait()
        except asyncio.CancelledError:
            cancelled.append(suffix)
            raise
        return _raw_response("")

    api._http._session.get = mock_session_get

    task = asyncio.create_task(api.get_all_raw_responses())
    while len(sent) < 2:
        await asyncio.sleep(0)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    # Only the two requests allowed by the semaphore were ever sent; both were
    # cancelled, and the queued ones never reached the session.
    assert len(sent) == 2
    assert sorted(cancelled) == sorted(sent)
    for _ in range(5):
        await asyncio.sleep(0)
    assert len(sent) == 2


API_XML = '<eta><api version="{}"/></eta>'


def _fixture_api(api_endpoint_data: dict, api_version: str, requested: list[str]):
    """Return an EtaAPI answering from the fixture; requested paths are listed."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)

    async def mock_get_request(suffix):
        requested.append(suffix)
        if suffix == "/user/api":
            return _raw_response(API_XML.format(api_version))
        if suffix in api_endpoint_data:
            return _raw_response(api_endpoint_data[suffix])
        raise ClientError(f"not in fixture: {suffix}")

    api._http.get_request = mock_get_request
    return api


async def _discover(api: EtaAPI, raw_responses: dict | None) -> bool:
    return await api.get_all_sensors(
        False, {}, {}, {}, {}, {}, raw_responses=raw_responses
    )


@pytest.mark.parametrize(
    ("load_fixture", "api_version"),
    [
        pytest.param("", "1.2", id="default-v12"),
        pytest.param("", "1.1", id="default-v11"),
        pytest.param("additional_data", "1.2", id="additional_data-v12"),
        pytest.param("additional_data", "1.1", id="additional_data-v11"),
    ],
    indirect=["load_fixture"],
)
@pytest.mark.asyncio
async def test_raw_data_collection_reuses_discovery_responses(
    load_fixture, api_version
):
    """The discovery records its responses; the collection only reads the rest.

    The result is the same as without the discovery's responses.
    """
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    discovery_requests: list[str] = []
    recorded: dict[str, str] = {}
    discovery_api = _fixture_api(api_endpoint_data, api_version, discovery_requests)

    is_new_api = await _discover(discovery_api, recorded)

    assert is_new_api is (api_version == "1.2")
    # every successful response, by the path it was requested with
    assert set(recorded) == set(discovery_requests) & {"/user/api", *api_endpoint_data}
    assert recorded["/user/api"] == API_XML.format(api_version)
    assert discovery_api._http.raw_responses is None

    requested: list[str] = []
    collection_api = _fixture_api(api_endpoint_data, api_version, requested)
    result = await collection_api.get_all_raw_responses(known=recorded)

    expected = {**api_endpoint_data, "/user/api": API_XML.format(api_version)}
    assert result == expected
    assert list(result)[0] == "/user/menu"
    assert set(requested) == set(expected) - set(recorded)
    assert "/user/menu" not in requested
    if api_version == "1.1":
        # the compatibility mode reads no varinfo
        assert requested
        assert all(path.startswith("/user/varinfo/") for path in requested)
    else:
        # only var endpoints whose varinfo was an error
        assert all(path.startswith("/user/var/") for path in requested)


@pytest.mark.asyncio
async def test_raw_data_collection_with_all_known_requests_nothing(load_fixture):
    """Responses known for everything: no request at all."""
    api_endpoint_data = load_fixture("api_endpoint_data.json")
    known = {**api_endpoint_data, "/user/api": API_XML.format("1.2")}
    requested: list[str] = []
    api = _fixture_api(api_endpoint_data, "1.2", requested)

    assert await api.get_all_raw_responses(known=known) == known
    assert requested == []


@pytest.mark.asyncio
async def test_get_text_records_only_when_asked():
    """Responses are recorded while raw_responses is set, error answers included."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    api._http.get_request = AsyncMock(return_value=_raw_response(API_XML.format("1.2")))

    await api.get_api_version()
    assert api._http.raw_responses is None

    api._http.raw_responses = {}
    await api.get_api_version()
    error = '<eta version="1.0"><error>Not found</error></eta>'
    api._http.get_request = AsyncMock(return_value=_raw_response(error))
    assert await api._http.get_text("/user/varinfo//1") == error

    assert api._http.raw_responses == {
        "/user/api": API_XML.format("1.2"),
        "/user/varinfo//1": error,
    }


@pytest.mark.asyncio
async def test_get_all_sensors_stops_recording_after_failure():
    """A failed discovery leaves the recording off."""
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    api.is_correct_api_version = AsyncMock(return_value=True)
    api._http.get_request = AsyncMock(side_effect=ClientError("boom"))
    recorded: dict[str, str] = {}

    with pytest.raises(ClientError):
        await _discover(api, recorded)

    assert api._http.raw_responses is None
    assert recorded == {}
