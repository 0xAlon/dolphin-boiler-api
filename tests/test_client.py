"""Tests for the client."""

import re
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp
import pytest

from dolphin_boiler_api import (
    DolphinAuthError,
    DolphinClient,
    DolphinConnectionError,
    DolphinDevice,
    DolphinDeviceOfflineError,
    DolphinError,
    DolphinLoginError,
    DolphinResponseError,
)
from dolphin_boiler_api.client import BASE_URL

from .conftest import API_KEY, DEVICE, EMAIL, PASSWORD, RECORDING, FakeDolphin

CREDENTIALS = {"email": EMAIL, "API_Key": API_KEY}
ERRORS = RECORDING["errors"]


async def test_login(
    session: aiohttp.ClientSession, base_url: str, api: FakeDolphin
) -> None:
    """The key from the login is used afterwards."""
    client = DolphinClient(session, EMAIL, base_url=base_url)
    assert client.email == EMAIL
    assert client.api_key is None
    with pytest.raises(DolphinAuthError, match="Not logged in"):
        await client.get_devices()
    assert api.requests == []

    assert await client.login(PASSWORD) == API_KEY
    assert client.api_key == API_KEY
    await client.get_devices()
    assert api.requests == [
        ("getAPIkey", {"email": EMAIL, "password": PASSWORD}),
        ("getDevices", CREDENTIALS),
    ]


async def test_login_rejected(client: DolphinClient, api: FakeDolphin) -> None:
    """A rejected login keeps the old key."""
    api.answers["getAPIkey"] = ERRORS["getAPIkey, wrong password"]["body"]
    with pytest.raises(DolphinLoginError):
        await client.login("wrong")
    assert client.api_key == API_KEY


@pytest.mark.parametrize("answer", ["", "\n", '{"Error": "Busy"}', "<html>"])
async def test_login_unexpected_answer(
    client: DolphinClient, api: FakeDolphin, answer: str
) -> None:
    """Only plain text is a key."""
    api.answers["getAPIkey"] = answer
    with pytest.raises(DolphinResponseError):
        await client.login(PASSWORD)
    assert client.api_key == API_KEY


async def test_get_devices(client: DolphinClient) -> None:
    """The devices of the account are returned."""
    assert await client.get_devices() == [
        DolphinDevice(device_id=DEVICE, nickname="<hidden str>", role="admin")
    ]


async def test_get_status(client: DolphinClient, api: FakeDolphin) -> None:
    """The status of the right device is requested."""
    status = await client.get_status(DEVICE)
    assert status.temperature == 15
    assert api.requests == [("getMainScreenData", {"deviceName": DEVICE} | CREDENTIALS)]


@pytest.mark.parametrize(("answer", "meter"), [("1", True), (1, True), ("0", False)])
async def test_has_energy_meter(
    client: DolphinClient, api: FakeDolphin, answer: object, meter: bool
) -> None:
    """The answer may be text or a number."""
    api.answers["isEnergyMeter"] = {"isEnergyMeter": answer}
    assert await client.has_energy_meter(DEVICE) is meter


@pytest.mark.parametrize(
    ("command", "endpoint", "fields"),
    [
        (lambda c: c.turn_on(DEVICE, 50), "turnOnManually", {"temperature": "50"}),
        (lambda c: c.turn_on(DEVICE, 50.0), "turnOnManually", {"temperature": "50.0"}),
        (lambda c: c.turn_off(DEVICE), "turnOffManually", {}),
        (
            lambda c: c.turn_on_fixed_temperature(DEVICE, 41),
            "setFixedTemperature",
            {"temperature": "41"},
        ),
        (
            lambda c: c.turn_off_fixed_temperature(DEVICE),
            "turnOffFixedTemperature",
            {},
        ),
        (lambda c: c.turn_on_sabbath_mode(DEVICE), "enableShabbat", {}),
        (lambda c: c.turn_off_sabbath_mode(DEVICE), "disableShabbat", {}),
    ],
)
async def test_commands(
    client: DolphinClient,
    api: FakeDolphin,
    command: Callable[[DolphinClient], Awaitable[None]],
    endpoint: str,
    fields: dict[str, str],
) -> None:
    """Every command sends the right request and accepts the recorded answer."""
    await command(client)
    assert api.requests == [(endpoint, {"deviceName": DEVICE} | fields | CREDENTIALS)]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (ERRORS["getMainScreenData, wrong key"]["body"], DolphinAuthError),
        (ERRORS["getMainScreenData, unknown device"]["body"], DolphinAuthError),
        ({"Error": "wifi_timeout"}, DolphinDeviceOfflineError),
        ({"Error": "Busy"}, DolphinResponseError),
        ({"Error": ""}, DolphinResponseError),
        ("<html>", DolphinResponseError),
        ("", DolphinResponseError),
        (b"\xff\xfe", DolphinResponseError),
        ([], DolphinResponseError),
        ({}, DolphinResponseError),
    ],
)
async def test_error_answers(
    client: DolphinClient, api: FakeDolphin, answer: Any, error: type[DolphinError]
) -> None:
    """Errors come with HTTP status 200."""
    api.answers["getMainScreenData"] = answer
    with pytest.raises(DolphinError) as info:
        await client.get_status(DEVICE)
    assert info.type is error


@pytest.mark.parametrize("answer", [{"a": 1}, [{}], ["text"]])
async def test_unexpected_device_list(
    client: DolphinClient, api: FakeDolphin, answer: Any
) -> None:
    """A device list needs an ID for every device."""
    api.answers["getDevices"] = answer
    with pytest.raises(DolphinResponseError):
        await client.get_devices()


@pytest.mark.parametrize("answer", [{}, []])
async def test_unexpected_energy_meter(
    client: DolphinClient, api: FakeDolphin, answer: Any
) -> None:
    """A missing answer is an error, not a no."""
    api.answers["isEnergyMeter"] = answer
    with pytest.raises(DolphinResponseError):
        await client.has_energy_meter(DEVICE)


async def test_http_error(client: DolphinClient, api: FakeDolphin) -> None:
    """The HTTP status is in the message."""
    api.status = 500
    with pytest.raises(DolphinResponseError, match="getDevices: HTTP 500"):
        await client.get_devices()


async def test_timeout(
    session: aiohttp.ClientSession, base_url: str, api: FakeDolphin
) -> None:
    """A slow answer is a connection error."""
    api.delay = 1
    client = DolphinClient(
        session, EMAIL, api_key=API_KEY, base_url=base_url, request_timeout=0.05
    )
    with pytest.raises(DolphinConnectionError, match="no answer in time"):
        await client.turn_on(DEVICE, 50)


async def test_no_connection(
    session: aiohttp.ClientSession, unused_tcp_port: int
) -> None:
    """The password is never part of an error message."""
    client = DolphinClient(
        session, EMAIL, base_url=f"http://127.0.0.1:{unused_tcp_port}"
    )
    with pytest.raises(DolphinConnectionError) as info:
        await client.login(PASSWORD)
    assert PASSWORD not in str(info.value)


async def test_session_stays_open(
    client: DolphinClient, session: aiohttp.ClientSession
) -> None:
    """The session belongs to the caller."""
    await client.get_devices()
    assert not session.closed


def test_default_address_is_encrypted() -> None:
    """Passwords are only sent over HTTPS."""
    assert re.fullmatch(r"https://api\.dolphinboiler\.com", BASE_URL)
