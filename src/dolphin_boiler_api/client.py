"""Async client for the Dolphin API."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp
from yarl import URL

from .exceptions import (
    DolphinAuthError,
    DolphinConnectionError,
    DolphinDeviceOfflineError,
    DolphinLoginError,
    DolphinResponseError,
)
from .models import DolphinDevice, DolphinStatus

BASE_URL = "https://api.dolphinboiler.com"
DEFAULT_TIMEOUT = 10.0

AUTH_FAILURE = "Authentication failure"
DEVICE_OFFLINE = "wifi_timeout"
LOGIN_FAILED = "failed"


class DolphinClient:
    """Client for one Dolphin account.

    The session belongs to the caller, who also has to close it.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        *,
        api_key: str | None = None,
        request_timeout: float = DEFAULT_TIMEOUT,
        base_url: str | URL = BASE_URL,
    ) -> None:
        """Create a client. Without an API key, call login() first."""
        self._session = session
        self._email = email
        self._api_key = api_key
        self._request_timeout = request_timeout
        self._base_url = URL(base_url)

    @property
    def email(self) -> str:
        """Return the user name of the account."""
        return self._email

    @property
    def api_key(self) -> str | None:
        """Return the API key, or None before the first login."""
        return self._api_key

    async def login(self, password: str) -> str:
        """Log in, keep the new API key and return it.

        Every login gives a new key. The previous ones keep working.
        """
        text = await self._request(
            "getAPIkey", {"email": self._email, "password": password}
        )
        if text.strip() == LOGIN_FAILED:
            raise DolphinLoginError("Dolphin rejected the user name or password")
        # The key is plain text, so JSON or HTML is never a key.
        if not text.strip() or text.lstrip().startswith(("{", "[", "<")):
            raise DolphinResponseError("Unexpected answer to the login")
        self._api_key = text
        return text

    async def get_devices(self) -> list[DolphinDevice]:
        """Return the water heaters on the account."""
        data = await self._call("getDevices")
        if not isinstance(data, list):
            raise DolphinResponseError("Unexpected device list")
        return [DolphinDevice.from_api(item) for item in data]

    async def get_status(self, device_id: str) -> DolphinStatus:
        """Return what a water heater is doing now."""
        return DolphinStatus.from_api(
            await self._call("getMainScreenData", deviceName=device_id)
        )

    async def has_energy_meter(self, device_id: str) -> bool:
        """Return whether a water heater measures its electric current.

        Dolphin has been seen to say no for a device that has a meter.
        """
        data = await self._call("isEnergyMeter", deviceName=device_id)
        if not isinstance(data, dict) or "isEnergyMeter" not in data:
            raise DolphinResponseError("Unexpected energy meter data")
        return str(data["isEnergyMeter"]) == "1"

    async def turn_on(self, device_id: str, temperature: float) -> None:
        """Heat the water to a temperature in °C.

        While the water is being heated, this changes the target.
        """
        await self._call(
            "turnOnManually", deviceName=device_id, temperature=temperature
        )

    async def turn_off(self, device_id: str) -> None:
        """Stop heating. This also turns off fixed temperature while heating."""
        await self._call("turnOffManually", deviceName=device_id)

    async def turn_on_fixed_temperature(
        self, device_id: str, temperature: float
    ) -> None:
        """Keep the water at a temperature in °C."""
        await self._call(
            "setFixedTemperature", deviceName=device_id, temperature=temperature
        )

    async def turn_off_fixed_temperature(self, device_id: str) -> None:
        """Stop keeping the water at a temperature."""
        await self._call("turnOffFixedTemperature", deviceName=device_id)

    async def turn_on_sabbath_mode(self, device_id: str) -> None:
        """Turn Sabbath mode on."""
        await self._call("enableShabbat", deviceName=device_id)

    async def turn_off_sabbath_mode(self, device_id: str) -> None:
        """Turn Sabbath mode off."""
        await self._call("disableShabbat", deviceName=device_id)

    async def _call(self, endpoint: str, **fields: str | float) -> Any:
        """Call an endpoint with the API key and return the decoded answer."""
        if self._api_key is None:
            raise DolphinAuthError("Not logged in")

        text = await self._request(
            endpoint, {**fields, "email": self._email, "API_Key": self._api_key}
        )
        try:
            data = json.loads(text)
        except ValueError as err:
            raise DolphinResponseError(f"Invalid JSON from {endpoint}") from err

        # Errors have HTTP status 200 and an "Error" field.
        if isinstance(data, dict) and "Error" in data:
            error = data["Error"]
            if error == AUTH_FAILURE:
                raise DolphinAuthError(f"{endpoint}: {error}")
            if error == DEVICE_OFFLINE:
                raise DolphinDeviceOfflineError(f"{endpoint}: {error}")
            raise DolphinResponseError(f"{endpoint}: {error}")
        return data

    async def _request(self, endpoint: str, fields: dict[str, str | float]) -> str:
        """Send a request and return the text of the answer."""
        url = self._base_url / f"HA/V1/{endpoint}.php"
        try:
            async with (
                asyncio.timeout(self._request_timeout),
                self._session.post(url, data=fields) as response,
            ):
                response.raise_for_status()
                return await response.text("utf-8")
        except TimeoutError as err:
            raise DolphinConnectionError(f"{endpoint}: no answer in time") from err
        except aiohttp.ClientResponseError as err:
            raise DolphinResponseError(f"{endpoint}: HTTP {err.status}") from err
        except aiohttp.ClientError as err:
            raise DolphinConnectionError(f"{endpoint}: {err}") from err
        except UnicodeDecodeError as err:
            raise DolphinResponseError(f"{endpoint}: unreadable answer") from err
