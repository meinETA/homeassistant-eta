#!/usr/bin/env python3
"""Report all writable endpoints which are not detected as writable entities.

This script runs EtaAPI.get_all_sensors() against the api_endpoint_data.json
fixture (all HTTP requests are answered from the fixture) and writes a
Markdown report of every menu endpoint which is marked as writable in its
varinfo response (isWritable="1"), but which was neither detected as a
writable sensor nor as a switch. Each endpoint is listed with the category it
was detected as instead (or the reason why it was not detected at all) and
the reason why it was not considered writable.

The reasons are collected from the debug log messages of the discovery code
(e.g. "Invalid validValues" warnings) and by checking the parsed endpoints
against the discovery's own predicates.

Endpoints which share their menu path with another URI (duplicates) are
omitted if at least one URI of that menu path was detected as writable.
"""

import argparse
import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

# Add the repository root to the path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from aiohttp import ClientSession
import xmltodict

from custom_components.eta_webservices._api.api_client import APIClient
from custom_components.eta_webservices._api.sensor_discovery_v11 import (
    SensorDiscoveryV11,
)
from custom_components.eta_webservices._api.sensor_discovery_v12 import (
    SensorDiscoveryV12,
)
from custom_components.eta_webservices._api.types import (
    VALID_SWITCH_OFFSET_VALUES,
    WRITABLE_SENSOR_UNITS,
    ETAEndpoint,
)
from custom_components.eta_webservices.api import EtaAPI

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
API_LOGGER_NAME = "custom_components.eta_webservices._api"

# Endpoints which are omitted from the report, matched by the end of their URI.
# /14217: size selection of the fresh water module (FWM > Warmwasser > Einstellungen >
# Baugröße), which has the two discrete validValues `1` and `2`, but is no switch.
IGNORED_URI_SUFFIXES = ("/14217",)

ERROR_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<eta version="1.0"><error>Not found in fixture</error></eta>'
)

RESULT_DICTS = [
    "float_dict",
    "switches_dict",
    "text_dict",
    "writable_dict",
    "pending_dict",
]

# Reason categories, in the order in which they are listed in the report
REASON_VARINFO_FAILED = "varinfo request failed"
REASON_VARINFO_PARSE = "varinfo could not be parsed"
REASON_VAR_FAILED = "var request failed"
REASON_DUPLICATE_REMOVED = "Removed as invalid duplicate"
REASON_INVALID_VALUE = "Placeholder value (xxx)"
REASON_UNKNOWN_TYPE = "Unknown sensor type"
REASON_CLASSIFY_EXCEPTION = "Exception during classification"
REASON_KEY_COLLISION = "Unique key collision"
REASON_UNKNOWN = "No reason recorded"


@dataclass
class UriEvents:
    """Log events of the discovery process which concern one URI."""

    reason: str | None = None
    details: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def set_reason(self, reason: str, details: str | None = None) -> None:
        """Set the decisive reason; a previous reason is demoted to a note."""
        if self.reason is not None:
            self.notes.append(f"{self.reason}: {'; '.join(self.details)}".rstrip(": "))
        self.reason = reason
        self.details = [details] if details else []


class LogCollector(logging.Handler):
    """Collect all log records of the API package."""

    def __init__(self) -> None:
        """Initialize the collector."""
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        """Store the record."""
        self.records.append(record)


class FixtureClient:
    """Answers the GET requests of the API client from the fixture."""

    def __init__(self, fixture_data: dict[str, str], api_version: str) -> None:
        """Initialize the fixture client."""
        self._fixture_data = fixture_data
        self._api_version = api_version
        self.missing: list[str] = []

    async def get_request(self, suffix: str):
        """Return a response mock with the fixture data of the endpoint."""
        if suffix in self._fixture_data:
            text = self._fixture_data[suffix]
        elif suffix == "/user/api":
            # The fixture does not contain the version endpoint
            text = (
                '<?xml version="1.0" encoding="utf-8"?>'
                f'<eta version="1.0"><api version="{self._api_version}" /></eta>'
            )
        else:
            self.missing.append(suffix)
            text = ERROR_XML
        response = AsyncMock()
        response.text = AsyncMock(return_value=text)
        return response


def parse_menu(menu_xml: str) -> dict[str, list[str]]:
    """Return the menu as a mapping of menu key to URIs, like the discovery does."""
    client = APIClient(AsyncMock(spec=ClientSession), "localhost", 8080)
    uri_dict: dict[str, list[str]] = {}
    client._evaluate_xml_dict(xmltodict.parse(menu_xml)["eta"]["menu"]["fub"], uri_dict)
    return uri_dict


def friendly_key(key: str) -> str:
    """Convert a menu key like _Kessel_Eingänge_Temp to Kessel > Eingänge > Temp."""
    return " > ".join(key.split("_")[1:])


def parse_fixture_xml(fixture_data: dict[str, str], suffix: str) -> dict | None:
    """Return the parsed <eta> node of a fixture entry, or None if it is missing."""
    if suffix not in fixture_data:
        return None
    try:
        return xmltodict.parse(fixture_data[suffix])["eta"]
    except Exception:
        return None


def var_value_node(fixture_data: dict[str, str], uri: str) -> dict:
    """Return the <value> node of the var endpoint of a URI, or {} if there is none."""
    eta = parse_fixture_xml(fixture_data, "/user/var/" + uri)
    value = eta.get("value") if eta is not None else None
    return value if isinstance(value, dict) else {}


def describe_var(fixture_data: dict[str, str], uri: str) -> str:
    """Describe the value of the var endpoint of a URI."""
    eta = parse_fixture_xml(fixture_data, "/user/var/" + uri)
    if eta is None:
        return "*missing*"
    if "error" in eta:
        error = eta["error"]
        return f"error: {error.get('#text', '') if isinstance(error, dict) else error}"
    value = eta.get("value")
    if not isinstance(value, dict):
        return "*no value*"
    str_value = value.get("@strValue", "")
    unit = value.get("@unit", "")
    return (
        f"`{str_value}` {unit}".strip()
        if str_value != ""
        else f"*empty* {unit}".strip()
    )


def varinfo_variable(fixture_data: dict[str, str], uri: str) -> dict:
    """Return the <variable> node of the varinfo endpoint of a URI, or {} if there is none."""
    eta = parse_fixture_xml(fixture_data, "/user/varinfo/" + uri)
    try:
        variable = eta["varInfo"]["variable"]  # type: ignore[index]
    except (KeyError, TypeError):
        return {}
    return variable if isinstance(variable, dict) else {}


def describe_valid_values(variable: dict) -> str | None:
    """Describe the validValues node of a varinfo variable."""
    valid_values = variable.get("validValues")
    if not isinstance(valid_values, dict):
        return None

    def str_value(node) -> str:
        return node.get("@strValue", "") if isinstance(node, dict) else str(node)

    if "min" in valid_values and "max" in valid_values:
        return (
            f"range `{str_value(valid_values['min'])}` – "
            f"`{str_value(valid_values['max'])}`"
        )
    if "value" in valid_values:
        values = valid_values["value"]
        count = len(values) if isinstance(values, list) else 1
        return f"{count} discrete value{'s' if count != 1 else ''}"
    return None


def describe_varinfo(fixture_data: dict[str, str], uri: str) -> str:
    """Describe type, unit and writability from the varinfo endpoint of a URI."""
    eta = parse_fixture_xml(fixture_data, "/user/varinfo/" + uri)
    if eta is None:
        return "*missing*"
    if "error" in eta:
        error = eta["error"]
        return f"error: {error.get('#text', '') if isinstance(error, dict) else error}"
    try:
        variable = eta["varInfo"]["variable"]
    except (KeyError, TypeError):
        return "*no variable*"
    parts = [f"type={variable.get('type', '?')}", f"unit=`{variable.get('@unit', '')}`"]
    if variable.get("@isWritable") == "1":
        parts.append("writable")
    if (valid_values := describe_valid_values(variable)) is not None:
        parts.append(valid_values)
    return ", ".join(parts)


def explain_unknown_type(
    discovery: SensorDiscoveryV12 | SensorDiscoveryV11,
    endpoint_info: ETAEndpoint,
    text_offset: str,
    legacy: bool,
) -> str:
    """Explain why an endpoint matched none of the sensor categories."""
    unit = endpoint_info["unit"]
    endpoint_type = endpoint_info["endpoint_type"]
    value = endpoint_info["value"]
    unit_str = f"unit `{unit}`" if unit else "empty unit"
    reasons = []

    if not discovery._is_float_sensor(endpoint_info):
        reasons.append(f"not float ({unit_str} is not a float unit)")

    if not discovery._is_switch(endpoint_info, text_offset):
        valid_values = endpoint_info["valid_values"]
        if legacy:
            switch_reason = f"advTextOffset `{text_offset}` is not a switch offset"
        elif valid_values is None:
            switch_reason = "no discrete validValues"
        elif "scaled_min_value" in valid_values:
            switch_reason = "validValues are a min/max range"
        elif len(valid_values) != 2:
            switch_reason = f"{len(valid_values)} discrete validValues instead of 2"
        else:
            switch_reason = (
                f"advTextOffset `{text_offset}` / values "
                f"{sorted(valid_values.values())} are not a known switch offset "
                f"{VALID_SWITCH_OFFSET_VALUES}"
            )
        reasons.append(f"not switch ({switch_reason})")

    if not discovery._is_text_sensor(endpoint_info):
        reasons.append(f"not text ({unit_str} with type `{endpoint_type}`)")
    elif legacy and value == "":
        reasons.append("not text (empty value)")

    if not legacy:
        if unit != "" or endpoint_type not in ("DEFAULT", "IEEE-754"):
            reasons.append(f"not pending ({unit_str} with type `{endpoint_type}`)")
        else:
            reasons.append(f"not pending (value `{value}`)")

    return "; ".join(reasons)


def explain_not_writable(endpoint_info: ETAEndpoint, legacy: bool) -> str:
    """Explain why a parsed endpoint was not detected as writable sensor."""
    unit = endpoint_info["unit"]
    unit_str = f"unit `{unit}`" if unit else "empty unit"
    reasons = []
    if unit not in WRITABLE_SENSOR_UNITS:
        reasons.append(f"{unit_str} is not a writable unit")
    if legacy:
        return "; ".join(reasons) or "v1.1 only checks the unit"

    valid_values = endpoint_info["valid_values"]
    if valid_values is None:
        # For non-writable units the range is never parsed, so this only adds
        # information if the unit itself is writable
        if unit in WRITABLE_SENSOR_UNITS:
            reasons.append("no usable validValues range")
    elif "scaled_min_value" not in valid_values:
        names = list(valid_values)
        shown = ", ".join(f"`{name}`" for name in names[:6])
        more = ", …" if len(names) > 6 else ""
        reasons.append(
            f"{len(names)} discrete validValues ({shown}{more}), but not a switch"
        )
    if not endpoint_info["is_writable"]:
        reasons.append("isWritable is not 1")
    return "; ".join(reasons) or "unknown"


class ReasonAnalyzer:
    """Assigns the collected log records to URIs."""

    def __init__(
        self,
        menu: dict[str, list[str]],
        parsed_infos: dict[str, tuple[ETAEndpoint, tuple]],
        fixture_data: dict[str, str],
        legacy: bool,
    ) -> None:
        """Initialize the analyzer."""
        self._menu = menu
        self._all_uris = {uri for uris in menu.values() for uri in uris}
        self._parsed_infos = parsed_infos
        self._fixture_data = fixture_data
        self._legacy = legacy
        self._discovery = (
            SensorDiscoveryV11(None) if legacy else SensorDiscoveryV12(None)  # type: ignore[arg-type]
        )
        self._client = APIClient(AsyncMock(spec=ClientSession), "localhost", 8080)
        self.events: dict[str, UriEvents] = defaultdict(UriEvents)

    def analyze(self, records: list[logging.LogRecord]) -> None:
        """Process all log records in chronological order."""
        for record in records:
            if not self._handle_known_record(record):
                self._handle_generic_record(record)

    def _handle_known_record(self, record: logging.LogRecord) -> bool:
        """Handle the log messages of the drop points of the discovery."""
        msg = str(record.msg)
        args = record.args if isinstance(record.args, tuple) else ()
        exc = (
            f"{type(record.exc_info[1]).__name__}: {record.exc_info[1]}"
            if record.exc_info and record.exc_info[1]
            else None
        )

        if msg.startswith("Failed to get varinfo for"):
            self.events[args[0]].set_reason(REASON_VARINFO_FAILED, str(args[1]))
        elif msg.startswith("Failed to parse varinfo for"):
            self.events[args[0]].set_reason(REASON_VARINFO_PARSE, exc)
        elif msg.startswith("Failed to get data for"):
            if self._legacy:
                self.events[args[0]].set_reason(REASON_VAR_FAILED, str(args[1]))
            else:
                # v1.2 injects a fallback value and continues with the endpoint
                self.events[args[0]].notes.append(f"var request failed: {args[1]}")
        elif msg.startswith("Node %s: keeping URI %s, removing"):
            key, kept_uri = args[0], args[1]
            if len(args) >= 4:
                removed = list(args[3])
            else:
                removed = [uri for uri in self._menu.get(key, []) if uri != kept_uri]
            for uri in removed:
                self.events[uri].set_reason(
                    REASON_DUPLICATE_REMOVED,
                    f"value is `xxx`/`---` or missing; kept `{kept_uri}` instead",
                )
        elif msg.startswith("Skipping potentially invalid endpoint"):
            self.events[args[1]].set_reason(
                REASON_INVALID_VALUE, "var value is `xxx` (offline CAN node or no data)"
            )
        elif msg.startswith("Not adding endpoint %s: Unknown type"):
            self.events[args[0]].set_reason(
                REASON_UNKNOWN_TYPE, self._explain_unknown_type(args[0])
            )
        elif msg.startswith("Invalid endpoint"):
            self.events[args[0]].set_reason(REASON_CLASSIFY_EXCEPTION, exc)
        elif msg.startswith("Skipping duplicate") and "sensor" in msg:
            uri = args[1] if len(args) >= 2 else None
            if uri in self._all_uris:
                self.events[uri].set_reason(
                    REASON_KEY_COLLISION,
                    f"unique key `{args[0]}` is already used by `{args[2]}`"
                    if len(args) >= 3
                    else f"unique key `{args[0]}` is already used",
                )
        else:
            return False
        return True

    def _handle_generic_record(self, record: logging.LogRecord) -> None:
        """Attach any other log message which mentions a URI as a note."""
        args = record.args if isinstance(record.args, tuple) else ()
        uris = {arg for arg in args if isinstance(arg, str) and arg in self._all_uris}
        if not uris or str(record.msg).startswith("Adding %s as"):
            return
        message = record.getMessage()
        for uri in uris:
            self.events[uri].notes.append(message)

    def _explain_unknown_type(self, uri: str) -> str:
        """Explain why an endpoint was classified as unknown type."""
        if self._legacy:
            endpoint_info, text_offset = self._legacy_endpoint_info(uri)
        elif uri in self._parsed_infos:
            endpoint_info, var_data_entry = self._parsed_infos[uri]
            text_offset = var_data_entry[2].get("@advTextOffset", "")
        else:
            return "endpoint info not available"
        if endpoint_info is None:
            return "endpoint info not available"
        return explain_unknown_type(
            self._discovery, endpoint_info, text_offset, self._legacy
        )

    def _legacy_endpoint_info(self, uri: str) -> tuple[ETAEndpoint | None, str]:
        """Rebuild the endpoint info like the v1.1 discovery does."""
        eta = parse_fixture_xml(self._fixture_data, "/user/var/" + uri)
        if eta is None or "value" not in eta:
            return None, ""
        raw = eta["value"]
        try:
            value, unit = self._client.parse_data(raw)
        except (KeyError, TypeError, ValueError):
            value, unit = raw.get("@strValue", ""), raw.get("@unit", "")
        return (
            ETAEndpoint(
                url=uri,
                valid_values=None,
                friendly_name="",
                unit=unit,
                endpoint_type="TEXT",
                value=value,
                is_writable=False,
                is_invalid=False,
            ),
            raw.get("@advTextOffset", ""),
        )


def escape_cell(text: str) -> str:
    """Escape text for usage in a Markdown table cell."""
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def write_report(
    output: Path,
    rows_by_reason: dict[str, list[dict]],
    stats: dict[str, int | str],
) -> None:
    """Write the Markdown report."""
    lines = [
        "# Writable ETA endpoints not detected as writable",
        "",
        "Generated by `tests/helpers/find_undetected_writable_endpoints.py`.",
        "",
        "## Summary",
        "",
        "| | Count |",
        "|---|---:|",
    ]
    lines.extend(f"| {name} | {value} |" for name, value in stats.items())

    if not rows_by_reason:
        lines += ["", "All writable endpoints were detected or filtered out."]
        output.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return

    lines += ["", "## Categories", "", "| Detected as | Endpoints |", "|---|---:|"]
    for reason, rows in rows_by_reason.items():
        anchor = (
            reason.lower()
            .replace(" ", "-")
            .replace("(", "")
            .replace(")", "")
            .replace("/", "")
            .replace(":", "")
        )
        lines.append(f"| [{reason}](#{anchor}) | {len(rows)} |")

    for reason, rows in rows_by_reason.items():
        lines += [
            "",
            f"## {reason}",
            "",
            "| Endpoint | URI | Why not writable | var value | varinfo |",
            "|---|---|---|---|---|",
        ]
        for row in rows:
            details = row["details"]
            if row["notes"]:
                details += "<br>" + "<br>".join(f"*{note}*" for note in row["notes"])
            if row["duplicates"]:
                details += (
                    "<br>*Same menu path: "
                    + ", ".join(f"`{d}`" for d in row["duplicates"])
                    + "*"
                )
            lines.append(
                "| "
                + " | ".join(
                    escape_cell(cell)
                    for cell in (
                        row["name"],
                        f"`{row['uri']}`",
                        details,
                        row["var"],
                        row["varinfo"],
                    )
                )
                + " |"
            )

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def run(args) -> int:
    """Run the discovery and write the report."""
    with args.endpoint_data.open("r", encoding="utf-8") as f:
        fixture_data: dict[str, str] = json.load(f)
    print(f"Loaded {len(fixture_data)} endpoint responses from {args.endpoint_data}")

    if "/user/menu" not in fixture_data:
        print("ERROR: /user/menu not found in endpoint data", file=sys.stderr)
        return 1
    menu = parse_menu(fixture_data["/user/menu"])
    uri_to_keys: dict[str, list[str]] = defaultdict(list)
    for key, uris in menu.items():
        for uri in uris:
            uri_to_keys[uri].append(key)
    print(f"Menu contains {len(menu)} entries with {len(uri_to_keys)} unique URIs")

    # Run the discovery with all requests answered from the fixture
    api = EtaAPI(AsyncMock(spec=ClientSession), "192.168.0.25", 8080)
    fixture_client = FixtureClient(fixture_data, args.api_version)
    api._http.get_request = fixture_client.get_request

    # Spy on the parsed varinfo data to be able to explain "Unknown type" endpoints
    parsed_infos: dict[str, tuple[ETAEndpoint, tuple]] = {}
    original_parse_varinfo = SensorDiscoveryV12._parse_varinfo

    def spy_parse_varinfo(self, data, fub, uri, var_data_entry):
        endpoint_info = original_parse_varinfo(self, data, fub, uri, var_data_entry)
        # copy, because switches get their valid values replaced later on
        parsed_infos[uri] = (ETAEndpoint(**endpoint_info), var_data_entry)
        return endpoint_info

    api_logger = logging.getLogger(API_LOGGER_NAME)
    collector = LogCollector()
    api_logger.addHandler(collector)
    previous_level = api_logger.level
    api_logger.setLevel(logging.DEBUG)

    result_dicts: dict[str, dict] = {name: {} for name in RESULT_DICTS}
    try:
        with patch.object(SensorDiscoveryV12, "_parse_varinfo", spy_parse_varinfo):
            print("Running EtaAPI.get_all_sensors()...")
            is_new_api = await api.get_all_sensors(
                args.force_legacy,
                *result_dicts.values(),
                stable_id=args.stable_id,
            )
    finally:
        api_logger.removeHandler(collector)
        api_logger.setLevel(previous_level)

    legacy = not is_new_api
    print(f"Discovery mode: {'v1.1 (legacy)' if legacy else 'v1.2'}")
    for name, values in result_dicts.items():
        print(f"  {name}: {len(values)}")
    if fixture_client.missing:
        print(
            f"  {len(fixture_client.missing)} requested endpoints were missing from the fixture"
        )

    detected_as: dict[str, str] = {}
    for name in (
        "pending_dict",
        "text_dict",
        "float_dict",
        "switches_dict",
        "writable_dict",
    ):
        for endpoint in result_dicts[name].values():
            detected_as[endpoint["url"]] = name
    writable_uris = {
        endpoint["url"]
        for name in ("writable_dict", "switches_dict")
        for endpoint in result_dicts[name].values()
    }

    analyzer = ReasonAnalyzer(menu, parsed_infos, fixture_data, legacy)
    analyzer.analyze(collector.records)

    # Find writable URIs which are not detected as writable and filter out uninteresting ones
    marked_writable = sorted(
        uri
        for uri in uri_to_keys
        if varinfo_variable(fixture_data, uri).get("@isWritable") == "1"
    )
    not_writable = [uri for uri in marked_writable if uri not in writable_uris]

    def get_endpoint_info(uri: str) -> ETAEndpoint | None:
        """Return the endpoint info as parsed by the discovery."""
        if legacy:
            return analyzer._legacy_endpoint_info(uri)[0]
        return parsed_infos.get(uri, (None,))[0]

    def get_unit(uri: str) -> str:
        """Return the unit determined by the discovery, or the raw var unit."""
        if (endpoint_info := get_endpoint_info(uri)) is not None:
            return endpoint_info["unit"]
        return var_value_node(fixture_data, uri).get("@unit", "")

    reported: list[str] = []
    filtered_duplicates = 0
    filtered_ignored = 0
    filtered_xxx = 0
    filtered_empty = 0
    filtered_unit = 0
    for uri in not_writable:
        group = {other for key in uri_to_keys[uri] for other in menu[key]}
        var_value = var_value_node(fixture_data, uri)
        if group & writable_uris:
            # duplicate which was detected as writable via another URI with the same menu path
            filtered_duplicates += 1
        elif uri.endswith(IGNORED_URI_SUFFIXES):
            filtered_ignored += 1
        elif args.filter_xxx and var_value.get("@strValue") == "xxx":
            filtered_xxx += 1
        elif (
            args.filter_empty
            and var_value.get("@advTextOffset") == "0"
            and var_value.get("@strValue") == ""
        ):
            filtered_empty += 1
        elif (
            args.filter_non_writable_units
            and get_unit(uri) not in WRITABLE_SENSOR_UNITS
        ):
            filtered_unit += 1
        else:
            reported.append(uri)
    filtered_total = (
        filtered_duplicates
        + filtered_ignored
        + filtered_xxx
        + filtered_empty
        + filtered_unit
    )

    category_names = {
        "float_dict": "Read-only float sensor",
        "text_dict": "Read-only text sensor",
        "pending_dict": "Pending sensor",
    }
    rows_by_reason: dict[str, list[dict]] = defaultdict(list)
    for uri in reported:
        events = analyzer.events.get(uri, UriEvents())
        if uri in detected_as:
            category = category_names.get(detected_as[uri], detected_as[uri])
            endpoint_info = get_endpoint_info(uri)
            details = (
                explain_not_writable(endpoint_info, legacy)
                if endpoint_info is not None
                else "endpoint info not available"
            )
        else:
            category = f"Not detected: {events.reason or REASON_UNKNOWN}"
            details = "; ".join(events.details)
        keys = uri_to_keys[uri]
        duplicates = sorted({other for key in keys for other in menu[key]} - {uri})
        rows_by_reason[category].append(
            {
                "name": "<br>".join(friendly_key(key) for key in keys),
                "uri": uri,
                "details": details,
                "notes": events.notes,
                "duplicates": duplicates,
                "var": describe_var(fixture_data, uri),
                "varinfo": describe_varinfo(fixture_data, uri),
            }
        )

    # Sort sections by number of endpoints, rows by name
    rows_by_reason = dict(
        sorted(rows_by_reason.items(), key=lambda item: (-len(item[1]), item[0]))
    )
    for rows in rows_by_reason.values():
        rows.sort(key=lambda row: (row["name"], row["uri"]))

    stats: dict[str, int | str] = {
        "Discovery mode": "v1.1 (legacy)" if legacy else "v1.2",
        "Unique URIs in menu": len(uri_to_keys),
        "URIs marked as writable in varinfo": len(marked_writable),
        "Detected as writable sensor": len(
            set(marked_writable)
            & {e["url"] for e in result_dicts["writable_dict"].values()}
        ),
        "Detected as switch": len(
            set(marked_writable)
            & {e["url"] for e in result_dicts["switches_dict"].values()}
        ),
        "Not detected as writable": len(not_writable),
        "Filtered out: duplicates (another URI with the same menu path was detected as writable)": filtered_duplicates,
        "Filtered out: ignored URIs ("
        + ", ".join(f"`*{suffix}`" for suffix in IGNORED_URI_SUFFIXES)
        + ")": filtered_ignored,
        "Filtered out: var value is `xxx`": filtered_xxx
        if args.filter_xxx
        else "disabled (`--no-filter-xxx`)",
        "Filtered out: `advTextOffset` 0 with empty `strValue`": filtered_empty
        if args.filter_empty
        else "disabled (`--no-filter-empty`)",
        "Filtered out: unit is not a writable unit": filtered_unit
        if args.filter_non_writable_units
        else "disabled (`--no-filter-non-writable-units`)",
        "**Writable endpoints reported**": f"**{len(reported)}**",
    }
    stats.update(
        {
            f"Discovered `{name}` entries": len(values)
            for name, values in result_dicts.items()
        }
    )

    write_report(args.output, rows_by_reason, stats)
    if args.json_output is not None:
        args.json_output.write_text(
            json.dumps(
                {"stats": stats, "rows_by_reason": rows_by_reason},
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

    print(
        f"\nWritable URIs not detected as writable: {len(not_writable)}, "
        f"filtered out: {filtered_total} ({filtered_duplicates} detected duplicates, "
        f"{filtered_ignored} ignored URIs, "
        f"{filtered_xxx} xxx values, {filtered_empty} empty values, "
        f"{filtered_unit} non-writable units)"
    )
    for reason, rows in rows_by_reason.items():
        print(f"  {len(rows):4d}  {reason}")
    print(f"✓ Wrote {len(reported)} writable endpoints to {args.output}")
    return 0


def main() -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(
        description="Report all writable endpoints which are not detected as writable entities",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Write undetected_writable_endpoints.md next to the tests directory
  %(prog)s

  # Use the legacy (v1.1) discovery mode
  %(prog)s --force-legacy --output undetected_writable_v11.md
        """,
    )
    parser.add_argument(
        "--endpoint-data",
        type=Path,
        default=FIXTURES_DIR / "api_endpoint_data.json",
        help="Path to api_endpoint_data.json (default: tests/fixtures/api_endpoint_data.json)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=FIXTURES_DIR.parent / "undetected_writable_endpoints.md",
        help="Output Markdown path (default: tests/undetected_writable_endpoints.md)",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=None,
        help="Optionally also write the report data as JSON to this path",
    )
    parser.add_argument(
        "--force-legacy",
        action="store_true",
        help="Force the legacy (v1.1) discovery mode",
    )
    parser.add_argument(
        "--filter-xxx",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Omit endpoints whose var value is `xxx` (offline CAN nodes or no data) "
        "from the report (default: enabled)",
    )
    parser.add_argument(
        "--filter-empty",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Omit endpoints whose var value has advTextOffset 0 and an empty strValue "
        "(e.g. menu folders) from the report (default: enabled)",
    )
    parser.add_argument(
        "--filter-non-writable-units",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Omit endpoints whose unit (as determined by the discovery) is not in "
        "WRITABLE_SENSOR_UNITS from the report (default: enabled)",
    )
    parser.add_argument(
        "--api-version",
        default="1.2",
        help="API version reported for /user/api if it is missing from the fixture (default: 1.2)",
    )
    parser.add_argument(
        "--stable-id",
        default="fixture",
        help="Stable id passed to the discovery, like the config flow does (default: fixture)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print the debug log of the discovery",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.ERROR,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    if not args.verbose:
        # The API logger is set to DEBUG during the discovery to collect the reasons,
        # don't print those records
        logging.getLogger(API_LOGGER_NAME).propagate = False

    try:
        return asyncio.run(run(args))
    except FileNotFoundError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
