"""HTTP client for ETA API communication."""

import asyncio
from datetime import datetime
import logging

from aiohttp import ClientResponseError, ClientSession, ClientTimeout
import xmltodict

from homeassistant.exceptions import HomeAssistantError

from ..const import (  # noqa: TID252
    DOMAIN,
    HTTP_CONNECT_TIMEOUT,
    HTTP_MENU_REQUEST_TIMEOUT,
    HTTP_REQUEST_TIMEOUT,
)
from .batch import note_request_started
from .raw_http import (
    IgnoredStatusResponse,
    get_text_ignoring_status,
    is_bad_status_line,
    mark_status_ignored,
)
from .types import FLOAT_SENSOR_UNITS, ETAError, MenuNode

_LOGGER = logging.getLogger(__name__)

MENU_PATH = "/user/menu"
VARINFO_PREFIX = "/user/varinfo/"
REQUEST_TIMEOUT = ClientTimeout(
    total=HTTP_REQUEST_TIMEOUT, sock_connect=HTTP_CONNECT_TIMEOUT
)
MENU_REQUEST_TIMEOUT = ClientTimeout(
    total=HTTP_MENU_REQUEST_TIMEOUT, sock_connect=HTTP_CONNECT_TIMEOUT
)


class EtaReadOnlyError(HomeAssistantError):
    """A write to the terminal was refused because read-only mode is on."""

    def __init__(self) -> None:
        """Create the error with its translated message.

        The English text is the fallback for str() outside Home Assistant's
        event loop (logs, tests); the UI still shows the translation.
        """
        super().__init__(
            "Read-only mode is on: writing to the ETA terminal is disabled.",
            translation_domain=DOMAIN,
            translation_key="read_only_mode",
        )


class APIClient:
    """Handles low-level HTTP and XML operations for ETA API."""

    def __init__(
        self,
        session: ClientSession,
        host: str,
        port: int,
        max_concurrent_requests: int = 5,
        request_semaphore: asyncio.Semaphore | None = None,
        read_only: bool = False,
    ) -> None:
        """Initialize HTTP client.

        :param session: aiohttp ClientSession for HTTP requests
        :param host: Hostname or IP address of the ETA device
        :param port: Port number of the ETA API
        :param read_only: refuse every POST request (read-only mode)
        """
        self.read_only = read_only
        self._session = session
        self._host = host
        self._port = int(port)
        self._max_concurrent_requests = max(1, int(max_concurrent_requests))
        self._request_semaphore = request_semaphore or asyncio.Semaphore(
            self._max_concurrent_requests
        )
        self._num_duplicates = 0
        # tree of the menu read by the last get_sensors_dict() call
        self.menu_tree: list[MenuNode] = []
        # set during a discovery: every response text read by get_text(), by
        # path (like /user/var//120/1/123), for the raw data collection
        self.raw_responses: dict[str, str] | None = None
        # set once the terminal answered a varinfo request with an invalid
        # status line: the varinfo requests are then read ignoring the status
        # (see raw_http.py)
        self.varinfo_ignore_status = False

    def _build_uri(self, suffix: str) -> str:
        """Build full URI from suffix."""
        return f"http://{self._host}:{self._port}{suffix}"

    async def get_request(self, suffix: str):
        """Execute GET request.

        Times out after HTTP_REQUEST_TIMEOUT seconds (the menu after
        HTTP_MENU_REQUEST_TIMEOUT), reading the response included.
        """
        timeout = MENU_REQUEST_TIMEOUT if suffix == MENU_PATH else REQUEST_TIMEOUT
        async with self._request_semaphore:
            note_request_started()
            return await self._session.get(self._build_uri(suffix), timeout=timeout)

    async def get_text(self, suffix: str) -> str:
        """Execute a GET request and return the response text.

        The text is recorded in self.raw_responses if that is set, error
        answers of the terminal included.

        A varinfo request which aiohttp rejects because of an invalid status
        line is read again ignoring the status, and so are all varinfo
        requests after it (self.varinfo_ignore_status). The recorded copy of
        such a response gets a marker comment (raw_http.mark_status_ignored),
        the returned text does not.
        """
        text, _ = await self._read_text(suffix)
        return text

    async def get_raw_text(self, suffix: str) -> str:
        """Execute a GET request and return the text as recorded for the raw data.

        Like get_text, but a response read ignoring its status line is
        returned with the marker comment.
        """
        _, raw_text = await self._read_text(suffix)
        return raw_text

    async def _read_text(self, suffix: str) -> tuple[str, str]:
        """Execute a GET request, return the text and its copy for the raw data.

        The copy is recorded in self.raw_responses if that is set (see get_text).
        """
        is_varinfo = suffix.startswith(VARINFO_PREFIX)
        if is_varinfo and self.varinfo_ignore_status:
            response = await self._get_text_ignoring_status(suffix)
        else:
            try:
                http_response = await self.get_request(suffix)
                text = await http_response.text()
            except ClientResponseError as err:
                if not (is_varinfo and is_bad_status_line(err)):
                    raise
                response = await self._get_text_ignoring_status(suffix)
                if not self.varinfo_ignore_status:
                    self.varinfo_ignore_status = True
                    _LOGGER.warning(
                        "The terminal answers varinfo requests with an invalid HTTP "
                        "status line (%s), reading them ignoring the status",
                        " ".join(str(err.message).split()),
                    )
            else:
                return self._record(suffix, text, text)
        return self._record(
            suffix,
            response.text,
            mark_status_ignored(response.text, response.status_line),
        )

    def _record(self, suffix: str, text: str, raw_text: str) -> tuple[str, str]:
        """Record raw_text in self.raw_responses if that is set; return both texts."""
        if self.raw_responses is not None:
            self.raw_responses[suffix] = raw_text
        return text, raw_text

    async def _get_text_ignoring_status(self, suffix: str) -> IgnoredStatusResponse:
        """Execute a GET request over a plain connection, ignoring the status line."""
        async with self._request_semaphore:
            note_request_started()
            return await get_text_ignoring_status(self._host, self._port, suffix)

    async def post_request(self, suffix: str, data: dict):
        """Execute POST request; raises EtaReadOnlyError in read-only mode."""
        if self.read_only:
            raise EtaReadOnlyError
        async with self._request_semaphore:
            return await self._session.post(
                self._build_uri(suffix), data=data, timeout=REQUEST_TIMEOUT
            )

    def _evaluate_xml_dict(self, xml_dict, uri_dict: dict, prefix: str = ""):
        """Recursively evaluate XML dictionary and extract URIs."""
        if isinstance(xml_dict, list):
            for child in xml_dict:
                self._evaluate_xml_dict(child, uri_dict, prefix)
        elif "object" in xml_dict:
            child = xml_dict["object"]
            new_prefix = f"{prefix}_{xml_dict['@name']}"
            # Store multiple URIs per key
            if new_prefix not in uri_dict:
                uri_dict[new_prefix] = []
            else:
                self._num_duplicates += 1
            # add parent to uri_dict and then evaluate the children
            if (uri := xml_dict["@uri"]) not in uri_dict[new_prefix]:
                uri_dict[new_prefix].append(uri)
            self._evaluate_xml_dict(child, uri_dict, new_prefix)
        else:
            key = f"{prefix}_{xml_dict['@name']}"
            if key not in uri_dict:
                uri_dict[key] = []
            else:
                self._num_duplicates += 1
            if (uri := xml_dict["@uri"]) not in uri_dict[key]:
                uri_dict[key].append(uri)

    async def get_menu(self):
        """Request the menu from the ETA API."""
        return xmltodict.parse(await self.get_text(MENU_PATH))

    def extract_uris(self, menu: dict) -> list[str]:
        """Return all unique URIs of a parsed menu, in the order of the menu.

        :param menu: Menu as returned by get_menu()
        :return: List of URIs, including the URIs of the fubs
        """
        uri_dict: dict[str, list[str]] = {}
        self._evaluate_xml_dict(menu["eta"]["menu"]["fub"], uri_dict)
        return list(dict.fromkeys(uri for uris in uri_dict.values() for uri in uris))

    @staticmethod
    def build_menu_tree(menu: dict) -> list[MenuNode]:
        """Return the menu as a tree of nodes, one root node per fub.

        Keeps the menu order and duplicated nodes (the same URI under several
        parents). Only groups get a "children" list.

        :param menu: Menu as returned by get_menu()
        :return: List of root nodes
        """

        def as_list(value) -> list:
            # xmltodict returns a single child as a dict instead of a list
            if value is None:
                return []
            return value if isinstance(value, list) else [value]

        def to_node(element: dict) -> MenuNode:
            node = MenuNode(uri=element["@uri"], name=element["@name"])
            children = [to_node(child) for child in as_list(element.get("object"))]
            if children:
                node["children"] = children
            return node

        root = menu["eta"]["menu"]
        if not isinstance(root, dict):
            return []
        return [to_node(fub) for fub in as_list(root.get("fub"))]

    async def get_sensors_dict(self):
        """Get flattened sensor dictionary with URIs.

        The tree of the menu that was read is kept in self.menu_tree.
        """
        menu = await self.get_menu()
        self.menu_tree = self.build_menu_tree(menu)
        uri_dict = {}
        self._evaluate_xml_dict(menu["eta"]["menu"]["fub"], uri_dict)
        return uri_dict

    def parse_data(
        self,
        data: dict,
        force_number_handling: bool = False,
        force_string_handling: bool = False,
    ) -> tuple[float | str, str]:
        """Parse data from ETA API response.

        :param data: XML data dict
        :param force_number_handling: Force numeric parsing
        :param force_string_handling: Force string parsing
        :param float_sensor_units: List of units that should be parsed as floats
        :return: Tuple of (value, unit)
        """
        _LOGGER.debug("Parsing data %s", data)
        unit = data["@unit"]
        if not force_string_handling and (
            unit in FLOAT_SENSOR_UNITS or force_number_handling
        ):
            scale_factor = int(data["@scaleFactor"])
            # ignore the decPlaces to avoid removing any additional precision the API values may have
            # i.e. the API may send a value of 444 with scaleFactor=10, but set decPlaces=0,
            # which would remove the decimal places and set the value to 44 instead of 44.4
            raw_value = float(data["#text"])
            value = raw_value / scale_factor
        else:
            value = data["@strValue"]
        return value, unit

    async def get_data_plus_raw(self, uri: str) -> tuple[float | str, str, dict]:
        """Get data with raw XML dict.

        :param uri: URI suffix
        :param float_sensor_units: List of units for float parsing
        :return: Tuple of (value, unit, raw_dict)
        """
        text = await self.get_text("/user/var/" + str(uri))
        data = xmltodict.parse(text)["eta"]["value"]
        value, unit = self.parse_data(data)
        return value, unit, data

    async def get_data(
        self, uri, force_number_handling=False, force_string_handling=False
    ) -> tuple[float | str, str]:
        """Request the data from a API URL.

        :param uri: ETA API url suffix, like /120/1/123
        :param force_number_handling: Set to true if the data should be treated as a number even if its unit is not in the list of valid float sensors
        :param force_string_handling: Set to true if the data should be treated as a string regardless of its unit
        :return: Parsed data as a Tuple[Value, Unit]
        :rtype: Tuple[Any,str]
        """
        text = await self.get_text("/user/var/" + str(uri))
        data = xmltodict.parse(text)["eta"]["value"]
        return self.parse_data(
            data,
            force_number_handling=force_number_handling,
            force_string_handling=force_string_handling,
        )

    async def get_all_data(self, sensor_list: dict[str, dict[str, bool]]):
        """Get all data from all endpoints.

        :param sensor_list: Dict[url, Dict[str, bool]] of sensors to query the data for
        :return: List of all data
        :rtype: Dict[str, Any]
        """

        tasks = [
            self.get_data(
                uri,
                force_number_handling=force_handlings.get(
                    "force_number_handling", False
                ),
                force_string_handling=force_handlings.get(
                    "force_string_handling", False
                ),
            )
            for uri, force_handlings in sensor_list.items()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        data_dict: dict[str, float | str] = {}
        for uri, result in zip(sensor_list.keys(), results, strict=False):
            if isinstance(result, BaseException):
                _LOGGER.debug("Failed to get data for %s: %s", uri, str(result))
            else:
                data_dict[uri] = result[0]  # extract value from (value, unit) tuple

        return data_dict

    def parse_errors(self, data) -> list[ETAError]:
        """Parse error data from ETA API.

        :param data: Error data from API
        :param host: Hostname for error dict
        :param port: Port for error dict
        :return: List of ETAError dicts
        """
        errors: list[ETAError] = []
        if isinstance(data, dict):
            data = [data]

        for fub in data:
            fub_name = fub.get("@name", "")
            fub_errors = fub.get("error", [])
            if isinstance(fub_errors, dict):
                fub_errors = [fub_errors]
            errors.extend(
                ETAError(
                    msg=error["@msg"],
                    priority=error["@priority"],
                    time=datetime.strptime(error["@time"], "%Y-%m-%d %H:%M:%S")
                    if error.get("@time", "") != ""
                    else datetime.now(),
                    text=error["#text"],
                    fub=fub_name,
                    host=self._host,
                    port=self._port,
                )
                for error in fub_errors
            )

        return errors

    @property
    def host(self) -> str:
        """Get host."""
        return self._host

    @property
    def num_duplicates(self) -> int:
        """Get number of duplicates found."""
        return self._num_duplicates

    @num_duplicates.setter
    def num_duplicates(self, value: int):
        """Set number of duplicates."""
        self._num_duplicates = value
