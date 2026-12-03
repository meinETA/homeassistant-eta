#!/usr/bin/env python3

"""Fixture server that emulates an ETA device without any upstream connection.

All incoming GET requests are answered from a fixture file (a flat JSON object
mapping request paths to XML response bodies, e.g. api_endpoint_data.json).
Paths that are not present in the fixture are answered with 404.

PUT and POST requests are not served from the fixture; they are only logged to
stdout (method, path, query and body) and answered with an empty 200.

Additionally, `/user/errors` always returns a hardcoded response containing a
single error for the "LagerUm." fub (regardless of the fixture content).

Usage:
  python fixture_server.py
  python fixture_server.py --listen-port 8081 --fixture ../fixtures/api_endpoint_data.json
"""

import argparse
import asyncio
import json
import logging
from pathlib import Path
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


def load_fixture(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def make_app(fixture: dict[str, str]) -> web.Application:
    async def handle(request: web.Request) -> web.Response:
        path = request.path

        if path == ERRORS_PATH:
            logging.debug(f"serving hardcoded errors response for {path}")
            return web.Response(
                text=ERRORS_RESPONSE,
                content_type="application/xml",
                charset="utf-8",
            )
        if path == API_PATH:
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


async def run(listen_port: int, fixture: dict[str, str]):
    runner = web.AppRunner(make_app(fixture))
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", listen_port)
    await site.start()

    print(f"Fixture server listening on http://0.0.0.0:{listen_port}")
    print(
        f"Serving {len(fixture)} fixture paths; {ERRORS_PATH} and {API_PATH} are hardcoded"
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
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    fixture = load_fixture(args.fixture)
    asyncio.run(run(args.listen_port, fixture))


if __name__ == "__main__":
    main()
