"""Tests for the data models."""

from dataclasses import FrozenInstanceError
from datetime import time
from typing import Any

import pytest

from dolphin_boiler_api import DolphinResponseError, DolphinStatus

from .conftest import RECORDING, main_screen

IDLE = RECORDING["devices"]["DEVICE_1"]["getMainScreenData"]["body"]


def test_idle() -> None:
    """An idle boiler has no target and no estimated time."""
    assert DolphinStatus.from_api(IDLE) == DolphinStatus(
        is_heating=False,
        temperature=15,
        target_temperature=None,
        estimated_end_time=None,
        shower_temperatures={1: 41, 2: 50, 3: 56, 4: 65},
        fixed_temperature=False,
        sabbath_mode=False,
        current=0,
        power=0,
        total_energy=0,
    )


def test_heating() -> None:
    """Heating adds the target, the time and the electric readings."""
    status = DolphinStatus.from_api(main_screen("heat"))
    assert status.is_heating
    assert status.target_temperature == 41
    assert status.estimated_end_time == time(4, 39)
    assert status.current == 11.4
    assert status.power == 2622


def test_fixed_temperature() -> None:
    """Fixed temperature is reported."""
    assert DolphinStatus.from_api(main_screen("fixed temperature on")).fixed_temperature


def test_sabbath_mode() -> None:
    """The field is missing when Sabbath mode is off."""
    assert DolphinStatus.from_api(main_screen("Sabbath mode on")).sabbath_mode
    assert "Shabbat" not in main_screen("Sabbath mode off")
    assert not DolphinStatus.from_api(main_screen("Sabbath mode off")).sabbath_mode


@pytest.mark.parametrize(
    ("value", "temperature"),
    [(45, 45), (45.5, 45.5), ("45.5", 45.5), (0, None), (-1, None), ("", None)]
    + [(value, None) for value in ("warm", None, True, "nan", "inf", [45])],
)
def test_temperature(value: Any, temperature: float | None) -> None:
    """Numbers may be text, and zero and below mean no reading."""
    assert (
        DolphinStatus.from_api(IDLE | {"Temperature": value}).temperature == temperature
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [("04:38", time(4, 38)), ("", None), ("soon", None), ("25:00", None), (5, None)],
)
def test_estimated_end_time(value: Any, expected: time | None) -> None:
    """Text that isn't a time is ignored."""
    status = DolphinStatus.from_api(IDLE | {"estimatedTargetTime": value})
    assert status.estimated_end_time == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ([{"temp": 41}, {"temp": "50"}], {1: 41, 2: 50}),
        ([{"drop": 2, "temp": 50}, {"drop": 1, "temp": 41}], {1: 41, 2: 50}),
        ([{"drop": 1}, "text", {"drop": "x", "temp": 50}], {}),
        (None, {}),
    ],
)
def test_shower_temperatures(value: Any, expected: dict[int, float]) -> None:
    """Incomplete items are skipped."""
    status = DolphinStatus.from_api(IDLE | {"showerTemperature": value})
    assert status.shower_temperatures == expected


@pytest.mark.parametrize("data", [{"Temperature": 45}, {"Power": "?"}, None, "ON"])
def test_missing_power(data: Any) -> None:
    """Unknown data is an error, so that it never looks like "off"."""
    with pytest.raises(DolphinResponseError):
        DolphinStatus.from_api(data)


def test_read_only() -> None:
    """A status can't be changed by accident."""
    status = DolphinStatus.from_api(IDLE)
    with pytest.raises(FrozenInstanceError):
        status.is_heating = True  # type: ignore[misc]
    with pytest.raises(TypeError):
        status.shower_temperatures[1] = 99  # type: ignore[index]
