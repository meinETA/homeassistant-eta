"""Pytest configuration and shared fixtures."""

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch):
    """Retry failed requests without waiting (see _api/retry.py)."""
    monkeypatch.setattr("custom_components.eta_webservices._api.retry.RETRY_DELAY", 0.0)


@pytest.fixture
def fake_read_values():
    """Return a factory of EtaAPI.read_values mocks answering from a value table.

    fake_read_values(values, asked=None) reads every request from values, by
    uri; the table is read at call time, so tests can change it between
    rounds. URIs not in the table are left out, like failed reads; the uris
    read are appended to asked.
    """
    from custom_components.eta_webservices.api import ValueBatch

    def factory(values, asked=None):
        async def read_values(requests, deadline=None, order=None):
            batch = ValueBatch(requested=len(requests))
            for key, request in requests.items():
                if asked is not None:
                    asked.append(request.uri)
                if request.uri in values:
                    batch.values[key] = values[request.uri]
            return batch

        return AsyncMock(side_effect=read_values)

    return factory


@pytest.fixture
def fixture_data_dir():
    """Return path to fixture data directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def load_fixture(request, fixture_data_dir):
    """Load fixture data from JSON files, optionally from a subdirectory.

    When used with indirect parametrization, ``request.param`` is treated as a
    subdirectory relative to the base fixtures directory (e.g. "additional_data").
    When used directly (no indirect param), files are loaded from the base directory.
    """

    subdir = getattr(request, "param", "")

    def _load(filename: str) -> dict:
        """Load and parse JSON fixture file."""
        fixture_path = fixture_data_dir / subdir / filename
        with open(fixture_path) as f:
            return json.load(f)

    return _load
