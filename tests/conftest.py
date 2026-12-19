"""A local server that answers with recorded Dolphin data."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from aiohttp import web
from pytest_aiohttp.plugin import AiohttpServer

from dolphin_boiler_api import DolphinClient

# Recorded from the real API, with personal data removed.
RECORDING: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "recording.json").read_text()
)
CHANGES = {change["step"]: change for change in RECORDING["changes"]}
EMAIL = "user@example.com"
PASSWORD = "test-password"
API_KEY = "test-key"
DEVICE = "DEVICE_1"


def main_screen(step: str) -> dict[str, Any]:
    """Return the recorded main screen after a step."""
    return dict(CHANGES[step]["main_screen"][-1]["body"])


class FakeDolphin:
    """Answers requests and remembers them."""

    def __init__(self) -> None:
        """Start with the recorded answers of an idle boiler."""
        device = RECORDING["devices"][DEVICE]
        self.answers: dict[str, Any] = {
            "getAPIkey": API_KEY,
            "getDevices": RECORDING["getDevices"]["body"],
            "getMainScreenData": device["getMainScreenData"]["body"],
            "isEnergyMeter": device["isEnergyMeter"]["body"],
        } | {
            change["request"]["endpoint"]: change["response"]["body"]
            for change in RECORDING["changes"]
        }
        self.status = 200
        self.delay = 0.0
        self.requests: list[tuple[str, dict[str, str]]] = []

    async def handle(self, request: web.Request) -> web.Response:
        """Answer a request."""
        endpoint = request.match_info["endpoint"]
        fields = {key: str(value) for key, value in (await request.post()).items()}
        self.requests.append((endpoint, fields))
        await asyncio.sleep(self.delay)
        answer = self.answers[endpoint]
        if isinstance(answer, bytes):
            return web.Response(body=answer, content_type="text/html")
        text = answer if isinstance(answer, str) else json.dumps(answer)
        # The real API also labels its JSON as HTML.
        return web.Response(text=text, status=self.status, content_type="text/html")


@pytest.fixture
def api() -> FakeDolphin:
    """Return the fake API."""
    return FakeDolphin()


@pytest.fixture
async def base_url(api: FakeDolphin, aiohttp_server: AiohttpServer) -> str:
    """Return the address of the fake API."""
    app = web.Application()
    app.router.add_post("/HA/V1/{endpoint}.php", api.handle)
    server = await aiohttp_server(app)
    return str(server.make_url("/"))


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Return a session."""
    async with aiohttp.ClientSession() as client_session:
        yield client_session


@pytest.fixture
def client(session: aiohttp.ClientSession, base_url: str) -> DolphinClient:
    """Return a client that is logged in."""
    return DolphinClient(session, EMAIL, api_key=API_KEY, base_url=base_url)
