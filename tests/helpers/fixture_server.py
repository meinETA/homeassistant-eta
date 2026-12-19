#!/usr/bin/env python3

"""Fixture server that emulates an ETA device without any upstream connection.

All incoming GET requests are answered from a fixture file (a flat JSON object
mapping request paths to XML response bodies, e.g. api_endpoint_data.json).
Paths that are not present in the fixture are answered with 404.

PUT and POST requests are not served from the fixture; they are only logged to
stdout (method, path, query and body) and answered with an empty 200.

Additionally, `/user/errors` always returns a hardcoded response containing a
single error for the "LagerUm." fub (regardless of the fixture content).

Timeout tests (--timeout-tests): a random set of var/varinfo endpoints of the
fixture does not answer in time, so the integration's requests time out. Some
of them only time out on their first request (the retry gets the data), the
others time out on every request (the endpoint stays unread). A request "times
out" by holding it for --timeout-delay seconds, longer than the timeouts of
the integration (30 s per request, 20 s for the API version check). The selection is printed at startup; --seed reproduces it.
--timeout-api lets /user/api time out as well, which fails the discovery.
The "first request only" state is kept in memory: restart the server to test
again.

Varinfo fallback tests (--varinfo-fault): every /user/varinfo/ request is
answered with a fault, to test the fallbacks of the v1.2 discovery:
  bad-status          the fixture body behind the invalid status line
                      "HTTP/1.1 0 Unknown" (as sent by some terminals). The
                      integration reads it again ignoring the status line and
                      stays in v1.2 mode, with the same entities as without
                      the fault.
  bad-status-garbage  the invalid status line and a body which is not XML. No
                      varinfo can be read, so the integration falls back to
                      the compatibility (v1.1) discovery.
  error               a valid status with the error answer of the terminal
                      ("Illegal resource identifier"). The integration falls
                      back to the compatibility (v1.1) discovery as well.
Paths missing from the fixture are still answered with 404, and the timeout
tests apply before the fault.

Usage:
  python fixture_server.py
  python fixture_server.py --listen-port 8081 --fixture ../fixtures/api_endpoint_data.json
  python fixture_server.py --timeout-tests --timeout-count 20 --seed 42
  python fixture_server.py --timeout-tests --timeout-api once
  python fixture_server.py --varinfo-fault bad-status
"""

import argparse
import asyncio
from collections import Counter
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import random
import signal

from aiohttp import web

SCRIPT_DIR = Path(__file__).parent
FIXTURE_PATH = SCRIPT_DIR / "../fixtures/api_endpoint_data.json"

ERRORS_PATH = "/user/errors"
ERRORS_RESPONSE = """<eta version="1.0">
<errors uri="/user/errors">
<fub uri="/40/10211" name="LagerUm."/>
</errors>
</eta>"""
API_PATH = "/user/api"
API_RESPONSE = """<?xml version=\"1.0\" encoding=\"utf-8\"?>
<eta xmlns=\"http://www.eta.co.at/rest/v1\" version=\"1.0\">
<api version=\"1.2\" uri=\"/user/api\"/>
</eta>"""

VARINFO_PREFIX = "/user/varinfo/"
VARINFO_FAULTS = ("none", "bad-status", "bad-status-garbage", "error")
# invalid status line of the terminal: "HTTP/1.1 0 Unknown"
BAD_STATUS = 0
BAD_STATUS_REASON = "Unknown"
GARBAGE_RESPONSE = "this is not XML <<<"
VARINFO_ERROR_RESPONSE = """<?xml version="1.0" encoding="utf-8"?>
<eta version="1.0" xmlns="http://www.eta.co.at/rest/v1">
 <error uri="{path}">Illegal resource identifier</error>
</eta>"""

# held longer than the request timeout of the integration (HTTP_REQUEST_TIMEOUT, 30 s)
DEFAULT_TIMEOUT_DELAY = 40.0
DEFAULT_TIMEOUT_COUNT = 10
DEFAULT_TIMEOUT_ONCE_RATIO = 0.5


def load_fixture(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


@dataclass
class TimeoutSimulator:
    """Decides which requests time out, by path."""

    # time out on the first request only
    once: set[str] = field(default_factory=set)
    # time out on every request
    always: set[str] = field(default_factory=set)
    delay: float = DEFAULT_TIMEOUT_DELAY
    requests: Counter[str] = field(default_factory=Counter)

    @classmethod
    def random(
        cls,
        fixture: dict[str, str],
        count: int,
        once_ratio: float,
        delay: float,
        seed: int,
    ) -> "TimeoutSimulator":
        """Select count random var/varinfo endpoints of the fixture.

        round(count * once_ratio) of them time out on the first request only,
        the others on every request.
        """
        candidates = sorted(
            path
            for path in fixture
            if path.startswith(("/user/var/", "/user/varinfo/"))
        )
        if count > len(candidates):
            raise ValueError(
                f"--timeout-count {count} is larger than the number of "
                f"var/varinfo endpoints in the fixture ({len(candidates)})"
            )
        selected = random.Random(seed).sample(candidates, count)
        once_count = round(count * once_ratio)
        return cls(
            once=set(selected[:once_count]),
            always=set(selected[once_count:]),
            delay=delay,
        )

    def should_time_out(self, path: str) -> bool:
        """Count the request and return True if it has to time out."""
        self.requests[path] += 1
        if path in self.always:
            return True
        return path in self.once and self.requests[path] == 1

    async def hold(self, request: web.Request) -> web.Response:
        """Hold the request until the client gave up, then answer with 504."""
        kind = "always" if request.path in self.always else "first request only"
        logging.warning(
            "simulating timeout for %s (%s, request %d)",
            request.path,
            kind,
            self.requests[request.path],
        )
        await asyncio.sleep(self.delay)
        return web.Response(status=504, text=f"Simulated timeout: {request.path}")

    def describe(self) -> str:
        """Return the selection for the startup output."""
        lines = [
            f"Timeout tests: requests are held for {self.delay:.0f} s",
            f"  first request only ({len(self.once)}):",
            *(f"    {path}" for path in sorted(self.once)),
            f"  every request ({len(self.always)}):",
            *(f"    {path}" for path in sorted(self.always)),
        ]
        return "\n".join(lines)


def varinfo_fault_response(path: str, body: str, fault: str) -> web.Response:
    """Return the faulty answer of a varinfo request (see --varinfo-fault)."""
    logging.debug(f"serving varinfo fault {fault} for {path}")
    if fault == "bad-status":
        return web.Response(
            status=BAD_STATUS,
            reason=BAD_STATUS_REASON,
            text=body,
            content_type="application/xml",
            charset="utf-8",
        )
    if fault == "bad-status-garbage":
        return web.Response(
            status=BAD_STATUS,
            reason=BAD_STATUS_REASON,
            text=GARBAGE_RESPONSE,
            content_type="text/plain",
        )
    return web.Response(
        text=VARINFO_ERROR_RESPONSE.format(path=path),
        content_type="application/xml",
        charset="utf-8",
    )


def make_app(
    fixture: dict[str, str],
    timeouts: TimeoutSimulator | None = None,
    varinfo_fault: str = "none",
) -> web.Application:
    async def handle(request: web.Request) -> web.Response:
        path = request.path

        if timeouts is not None and timeouts.should_time_out(path):
            return await timeouts.hold(request)

        if path == ERRORS_PATH:
            logging.debug(f"serving hardcoded errors response for {path}")
            return web.Response(
                text=ERRORS_RESPONSE,
                content_type="application/xml",
                charset="utf-8",
            )
        if path == API_PATH and path not in fixture:
            logging.debug(f"serving hardcoded api response for {path}")
            return web.Response(
                text=API_RESPONSE,
                content_type="application/xml",
                charset="utf-8",
            )

        body = fixture.get(path)
        if body is None:
            logging.warning(f"path not in fixture: {path}")
            return web.Response(status=404, text=f"Not in fixture: {path}")

        if varinfo_fault != "none" and path.startswith(VARINFO_PREFIX):
            return varinfo_fault_response(path, body, varinfo_fault)

        logging.debug(f"serving fixture for {path}")
        return web.Response(
            text=body,
            content_type="application/xml",
            charset="utf-8",
        )

    async def handle_write(request: web.Request) -> web.Response:
        body = await request.text()
        print(
            f"[{request.method}] {request.path_qs}"
            + (f"\n  body: {body}" if body else ""),
            flush=True,
        )
        return web.Response(status=200)

    app = web.Application()
    # Catch-all: every GET request is redirected to the fixture
    app.router.add_get("/{tail:.*}", handle)
    # PUT/POST requests are only logged to stdout
    app.router.add_put("/{tail:.*}", handle_write)
    app.router.add_post("/{tail:.*}", handle_write)
    return app


async def run(
    listen_port: int,
    fixture: dict[str, str],
    timeouts: TimeoutSimulator | None = None,
    varinfo_fault: str = "none",
):
    runner = web.AppRunner(make_app(fixture, timeouts, varinfo_fault))
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", listen_port)
    await site.start()

    print(f"Fixture server listening on http://0.0.0.0:{listen_port}")
    print(
        f"Serving {len(fixture)} fixture paths; {ERRORS_PATH} is hardcoded, {API_PATH} is too if it's not found in the fixture"
    )
    if timeouts is not None:
        print(timeouts.describe())
    if varinfo_fault != "none":
        print(
            f"Varinfo fallback tests: every varinfo request is answered with {varinfo_fault}"
        )
    print("Press Ctrl-C to quit")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    await stop.wait()
    await runner.cleanup()


def parse_args():
    parser = argparse.ArgumentParser(
        description="Serve ETA API responses from a fixture file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--listen-port",
        type=int,
        default=8081,
        help="Local port to listen on (default: 8081)",
    )
    parser.add_argument(
        "--fixture",
        type=Path,
        default=FIXTURE_PATH,
        help=f"Path to the fixture file (default: {FIXTURE_PATH})",
    )
    timeout_group = parser.add_argument_group("timeout tests")
    timeout_group.add_argument(
        "--timeout-tests",
        action="store_true",
        help="Let a random set of var/varinfo endpoints time out",
    )
    timeout_group.add_argument(
        "--timeout-count",
        type=int,
        default=DEFAULT_TIMEOUT_COUNT,
        help=f"Number of endpoints which time out (default: {DEFAULT_TIMEOUT_COUNT})",
    )
    timeout_group.add_argument(
        "--timeout-once-ratio",
        type=float,
        default=DEFAULT_TIMEOUT_ONCE_RATIO,
        help=(
            "Share of these endpoints which only time out on their first request, "
            f"the others time out on every request (default: {DEFAULT_TIMEOUT_ONCE_RATIO})"
        ),
    )
    timeout_group.add_argument(
        "--timeout-api",
        choices=["never", "once", "always"],
        default="never",
        help="Let /user/api time out as well (default: never)",
    )
    timeout_group.add_argument(
        "--timeout-delay",
        type=float,
        default=DEFAULT_TIMEOUT_DELAY,
        help=(
            "Seconds a request is held before it is answered with 504, must be "
            "longer than the timeout of the client "
            f"(default: {DEFAULT_TIMEOUT_DELAY:.0f})"
        ),
    )
    timeout_group.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Seed of the random selection (default: random, printed at startup)",
    )
    varinfo_group = parser.add_argument_group("varinfo fallback tests")
    varinfo_group.add_argument(
        "--varinfo-fault",
        choices=VARINFO_FAULTS,
        default="none",
        help=(
            "Answer every varinfo request with a fault: bad-status (the fixture "
            "body behind the status line 'HTTP/1.1 0 Unknown'), bad-status-garbage "
            "(the same status line and a body which is not XML) or error (the "
            "error answer of the terminal) (default: none)"
        ),
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging"
    )
    args = parser.parse_args()
    if not 0 <= args.timeout_once_ratio <= 1:
        parser.error("--timeout-once-ratio must be between 0 and 1")
    if args.timeout_count < 0:
        parser.error("--timeout-count must not be negative")
    return args


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    fixture = load_fixture(args.fixture)
    timeouts = None
    if args.timeout_tests:
        seed = args.seed if args.seed is not None else random.randrange(2**32)
        print(f"Timeout tests: seed {seed}")
        try:
            timeouts = TimeoutSimulator.random(
                fixture,
                args.timeout_count,
                args.timeout_once_ratio,
                args.timeout_delay,
                seed,
            )
        except ValueError as err:
            raise SystemExit(f"ERROR: {err}") from err
        if args.timeout_api == "once":
            timeouts.once.add(API_PATH)
        elif args.timeout_api == "always":
            timeouts.always.add(API_PATH)
    asyncio.run(run(args.listen_port, fixture, timeouts, args.varinfo_fault))


if __name__ == "__main__":
    main()
