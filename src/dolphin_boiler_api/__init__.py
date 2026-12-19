"""Async client for the Dolphin smart water heater API."""

from .client import DolphinClient
from .exceptions import (
    DolphinAuthError,
    DolphinConnectionError,
    DolphinDeviceOfflineError,
    DolphinError,
    DolphinLoginError,
    DolphinResponseError,
)
from .models import DolphinDevice, DolphinStatus

__all__ = [
    "DolphinAuthError",
    "DolphinClient",
    "DolphinConnectionError",
    "DolphinDevice",
    "DolphinDeviceOfflineError",
    "DolphinError",
    "DolphinLoginError",
    "DolphinResponseError",
    "DolphinStatus",
]
