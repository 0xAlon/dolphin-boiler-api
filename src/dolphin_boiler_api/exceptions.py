"""Errors raised by the Dolphin API client."""


class DolphinError(Exception):
    """Base error for the Dolphin API."""


class DolphinConnectionError(DolphinError):
    """Dolphin could not be reached or did not answer in time.

    A command may still have worked, because only the answer may have been lost.
    """


class DolphinAuthError(DolphinError):
    """Dolphin rejected the API key, or the device is not on the account.

    The API gives the same answer in both cases.
    """


class DolphinLoginError(DolphinAuthError):
    """Dolphin rejected the user name or password."""


class DolphinResponseError(DolphinError):
    """Dolphin answered with an error or with unexpected data."""


class DolphinDeviceOfflineError(DolphinResponseError):
    """Dolphin can't reach the device."""
