"""Tests for the retry of failed requests (discovery and raw data collection)."""

import asyncio
from unittest.mock import AsyncMock

from aiohttp import ClientConnectorError, ClientError, ClientSession
import pytest

from custom_components.eta_webservices._api import retry as retry_module
from custom_components.eta_webservices._api.retry import (
    is_transient_error,
    retry_failed_requests,
    summarize_errors,
)
from custom_components.eta_webservices.api import (
    EtaAPI,
    failed_raw_response,
    is_failed_raw_response,
)

API_XML = '<eta><api version="{}"/></eta>'
ERROR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0"><error>Illegal resource identifier</error></eta>'
)


def _response(text: str):
    response = AsyncMock()
    response.text = AsyncMock(return_value=text)
    return response


# ---------------------------------------------------------------------------
# retry_failed_requests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("err", "transient"),
    [
        (TimeoutError(), True),
        (ClientError("boom"), True),
        (ConnectionResetError(), True),
        (ValueError("varinfo returned error"), False),
        (KeyError("value"), False),
    ],
)
def test_is_transient_error(err, transient):
    """Only network errors and timeouts are retried."""
    assert is_transient_error(err) is transient


def test_summarize_errors():
    """Errors are counted by type, the most frequent first."""
    errors = {"a": TimeoutError(), "b": ClientError(), "c": TimeoutError()}
    assert summarize_errors(errors) == "TimeoutError: 2, ClientError: 1"


async def test_retry_moves_successful_requests_to_results():
    """A transient failure is retried; other failures are left alone."""
    attempts: list[str] = []

    async def request(key):
        attempts.append(key)
        return f"result {key}"

    failed = {"a": TimeoutError(), "b": ValueError("error answer")}
    results: dict[str, str] = {}

    await retry_failed_requests(failed, request, results, "Test")

    assert attempts == ["a"]
    assert results == {"a": "result a"}
    assert list(failed) == ["b"]


async def test_retry_keeps_newest_error_and_stops_on_error_answer():
    """A request answered with an error is not retried again."""
    attempts: list[str] = []

    async def request(key):
        attempts.append(key)
        if key == "a":
            raise ValueError("now an error answer")
        raise ClientError("still unreachable")

    failed: dict[str, BaseException] = {"a": TimeoutError(), "b": TimeoutError()}

    await retry_failed_requests(failed, request, {}, "Test", rounds=3)

    assert attempts.count("a") == 1
    assert attempts.count("b") == 3
    assert isinstance(failed["a"], ValueError)
    assert isinstance(failed["b"], ClientError)


async def test_retry_round_gives_up_after_consecutive_failures(monkeypatch):
    """A round stops after too many failures in a row, the next one starts over."""
    monkeypatch.setattr(retry_module, "RETRY_MAX_CONSECUTIVE_FAILURES", 2)
    attempts: list[int] = []

    async def request(key):
        attempts.append(key)
        raise TimeoutError

    failed: dict[int, BaseException] = {key: TimeoutError() for key in range(10)}

    await retry_failed_requests(failed, request, {}, "Test", rounds=2)

    assert attempts == [0, 1, 0, 1]
    assert len(failed) == 10


async def test_retry_times_out_hanging_requests(monkeypatch):
    """A hanging retry is stopped by the retry timeout."""
    monkeypatch.setattr(retry_module, "RETRY_TIMEOUT", 0.01)

    async def request(_key):
        await asyncio.sleep(10)

    failed: dict[str, BaseException] = {"a": ClientError()}

    await retry_failed_requests(failed, request, {}, "Test", rounds=1)

    assert isinstance(failed["a"], TimeoutError)


async def test_retry_reports_progress_and_waits(monkeypatch):
    """Every round reports its progress and waits delay * round number."""
    sleeps: list[float] = []

    async def fake_sleep(delay):
        sleeps.append(delay)

    monkeypatch.setattr(retry_module.asyncio, "sleep", fake_sleep)
    messages: list[tuple[str, float | None]] = []

    async def request(_key):
        raise TimeoutError

    await retry_failed_requests(
        {"a": TimeoutError()},
        request,
        {},
        "Test",
        lambda message, progress: messages.append((message, progress)),
        rounds=2,
        delay=5,
    )

    assert sleeps == [5, 10]
    assert messages == [
        ("Retrying 1 failed requests (round 1)", None),
        ("Retrying 1 failed requests (round 2)", None),
    ]


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------


def _fixture_api(fixture: dict, api_version: str, fail) -> EtaAPI:
    """Return an EtaAPI answering from the fixture.

    fail(suffix, attempt) returns an exception to raise instead, or None.
    """
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    attempts: dict[str, int] = {}

    async def get_request(suffix):
        attempts[suffix] = attempts.get(suffix, 0) + 1
        if (err := fail(suffix, attempts[suffix])) is not None:
            raise err
        if suffix == "/user/api":
            return _response(API_XML.format(api_version))
        return _response(fixture.get(suffix, ERROR_XML))

    api._http.get_request = get_request
    return api


async def _discover(
    fixture: dict,
    api_version: str,
    fail=lambda *_: None,
    raw_responses: dict | None = None,
):
    api = _fixture_api(fixture, api_version, fail)
    dicts: list[dict] = [{}, {}, {}, {}, {}]
    unread: dict[str, BaseException] = {}
    await api.get_all_sensors(
        False, *dicts, raw_responses=raw_responses, unread_endpoints=unread
    )
    return dicts, unread


def _without_url(dicts: list[dict], url: str) -> list[dict]:
    return [
        {key: value for key, value in d.items() if value["url"] != url} for d in dicts
    ]


def _urls(dicts: list[dict]) -> set[str]:
    return {value["url"] for d in dicts for value in d.values()}


def _float_url(dicts: list[dict]) -> str:
    """Return the URL of a float sensor which is no writable sensor."""
    writable_urls = {value["url"] for value in dicts[3].values()}
    return next(
        value["url"] for value in dicts[0].values() if value["url"] not in writable_urls
    )


@pytest.mark.parametrize("api_version", ["1.2", "1.1"])
async def test_discovery_retries_temporary_failures(load_fixture, api_version):
    """Requests which fail once are retried: the result does not change."""
    fixture = load_fixture("api_endpoint_data.json")
    baseline, _ = await _discover(fixture, api_version)

    def fail(suffix, attempt):
        if (
            suffix.startswith("/user/var")
            and attempt == 1
            and sum(map(ord, suffix)) % 3 == 0
        ):
            return ClientConnectorError(AsyncMock(), OSError("unreachable"))
        return None

    dicts, unread = await _discover(fixture, api_version, fail)

    assert unread == {}
    assert dicts == baseline


@pytest.mark.parametrize(
    ("api_version", "endpoint"),
    [("1.2", "var"), ("1.2", "varinfo"), ("1.1", "var")],
)
async def test_discovery_reports_unread_endpoints(
    load_fixture, api_version, endpoint, caplog
):
    """An endpoint which cannot be read at all is left out and reported.

    The v1.2 discovery must not classify it with a fallback value.
    """
    fixture = load_fixture("api_endpoint_data.json")
    baseline, _ = await _discover(fixture, api_version)
    url = _float_url(baseline)

    def fail(suffix, _attempt):
        return TimeoutError() if suffix == f"/user/{endpoint}/{url}" else None

    dicts, unread = await _discover(fixture, api_version, fail)

    assert list(unread) == [url]
    assert isinstance(unread[url], TimeoutError)
    assert url not in _urls(dicts)
    assert dicts == _without_url(baseline, url)
    assert "1 endpoints could not be read" in caplog.text


async def test_discovery_does_not_retry_error_answers(load_fixture):
    """An error answer of the terminal is no unread endpoint."""
    fixture = load_fixture("api_endpoint_data.json")
    baseline, _ = await _discover(fixture, "1.2")
    url = _float_url(baseline)
    requested: list[str] = []

    def fail(suffix, _attempt):
        requested.append(suffix)

    fixture = {**fixture, f"/user/var/{url}": ERROR_XML}
    dicts, unread = await _discover(fixture, "1.2", fail)

    assert unread == {}
    assert requested.count(f"/user/var/{url}") == 1
    # classified with the fallback value, as before
    assert url in _urls(dicts)


@pytest.mark.parametrize(
    ("api_version", "endpoint"),
    [("1.2", "var"), ("1.2", "varinfo"), ("1.1", "var")],
)
async def test_collection_keeps_what_the_discovery_got(
    load_fixture, api_version, endpoint
):
    """A request the discovery could not read is not requested again.

    The discovery records a placeholder for it; the raw data collection
    afterwards keeps it, even if the terminal is reachable again.
    """
    fixture = load_fixture("api_endpoint_data.json")
    baseline, _ = await _discover(fixture, api_version)
    url = _float_url(baseline)
    suffix = f"/user/{endpoint}/{url}"
    recorded: dict[str, str] = {}

    _, unread = await _discover(
        fixture,
        api_version,
        lambda path, _attempt: TimeoutError() if path == suffix else None,
        recorded,
    )

    assert list(unread) == [url]
    assert recorded[suffix] == failed_raw_response(suffix, TimeoutError(), "discovery")
    assert "during discovery: TimeoutError" in recorded[suffix]

    requested: list[str] = []

    def log_requests(path, _attempt):
        requested.append(path)

    result = await _fixture_api(
        fixture, api_version, log_requests
    ).get_all_raw_responses(known=recorded)

    assert suffix not in requested
    assert result[suffix] == recorded[suffix]
    # everything else is the real data
    assert [path for path, text in result.items() if is_failed_raw_response(text)] == [
        suffix
    ]
    if endpoint == "varinfo":
        # the discovery never requested the var endpoint, so the collection does
        assert f"/user/var/{url}" in requested
        assert result[f"/user/var/{url}"] == fixture[f"/user/var/{url}"]
