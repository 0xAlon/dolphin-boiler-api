"""Data returned by the Dolphin API."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import time
from types import MappingProxyType
from typing import Any, Self

from .exceptions import DolphinResponseError


def to_number(value: Any) -> float | None:
    """Return a number from a number or numeric text, or None."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def to_temperature(value: Any) -> float | None:
    """Return a temperature. Zero and below mean that there is no reading."""
    number = to_number(value)
    return number if number is not None and number > 0 else None


def to_time(value: Any) -> time | None:
    """Return a time from text such as "04:38"."""
    if not isinstance(value, str):
        return None
    try:
        return time.fromisoformat(value)
    except ValueError:
        return None


def to_showers(value: Any) -> Mapping[int, float]:
    """Return the temperature that is needed for each number of showers."""
    showers: dict[int, float] = {}
    for position, item in enumerate(value if isinstance(value, list) else [], 1):
        if not isinstance(item, dict):
            continue
        temperature = to_temperature(item.get("temp"))
        number = to_number(item.get("drop", position))
        if temperature is not None and number is not None:
            showers[int(number)] = temperature
    return MappingProxyType(showers)


@dataclass(frozen=True, slots=True, kw_only=True)
class DolphinDevice:
    """A water heater on the account."""

    device_id: str
    nickname: str | None = None
    role: str | None = None

    @classmethod
    def from_api(cls, data: Any) -> Self:
        """Create a device from an item of the device list."""
        if not isinstance(data, dict) or not data.get("deviceName"):
            raise DolphinResponseError("Unexpected device in the device list")
        return cls(
            device_id=str(data["deviceName"]),
            nickname=data.get("nickname"),
            role=data.get("role"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class DolphinStatus:
    """What a water heater is doing now.

    A value is None when Dolphin doesn't send it.
    """

    is_heating: bool
    """Whether the water is being heated."""
    temperature: float | None
    """Water temperature in °C."""
    target_temperature: float | None
    """Target in °C. Dolphin only sends it while it is in use."""
    estimated_end_time: time | None
    """Local time without a date, only while heating."""
    shower_temperatures: Mapping[int, float]
    """Number of showers -> temperature in °C that is needed for them."""
    fixed_temperature: bool
    """Whether the water is kept at a fixed temperature."""
    sabbath_mode: bool
    """Whether Sabbath mode is on."""
    current: float | None
    """Electric current in A."""
    power: float | None
    """Electric power in W."""
    total_energy: float | None
    """Electric energy in Wh."""

    @classmethod
    def from_api(cls, data: Any) -> Self:
        """Create a status from the main screen data."""
        if not isinstance(data, dict) or data.get("Power") not in ("ON", "OFF"):
            raise DolphinResponseError("Unexpected main screen data")
        return cls(
            is_heating=data["Power"] == "ON",
            temperature=to_temperature(data.get("Temperature")),
            target_temperature=to_temperature(data.get("targetTemperature")),
            estimated_end_time=to_time(data.get("estimatedTargetTime")),
            shower_temperatures=to_showers(data.get("showerTemperature")),
            fixed_temperature=data.get("fixedTemperature") == "ON",
            # Only sent while Sabbath mode is on.
            sabbath_mode=data.get("Shabbat") == "ON",
            current=to_number(data.get("Energy")),
            power=to_number(data.get("PowerW")),
            total_energy=to_number(data.get("TotalEnergyWh")),
        )
