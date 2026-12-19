# dolphin-boiler-api

Async Python client for [Dolphin](https://www.dolphinboiler.com) smart water heaters.
It is used by the [Dolphin integration for Home Assistant](https://github.com/0xAlon/dolphin).

This is a community project and is not affiliated with Dolphin.

## Installation

```bash
pip install dolphin-boiler-api
```

Requires Python 3.13 or newer.

## Usage

```python
import asyncio

import aiohttp

from dolphin_boiler_api import DolphinClient


async def main() -> None:
    async with aiohttp.ClientSession() as session:
        client = DolphinClient(session, "user@example.com")
        await client.login("password")

        for device in await client.get_devices():
            status = await client.get_status(device.device_id)
            print(device.nickname, status.temperature, status.is_heating)


asyncio.run(main())
```

Store `client.api_key` and pass it as `api_key=` to continue without a new login.

## Methods

| Method | Description |
|---|---|
| `login(password)` | Get a new API key. Earlier keys keep working. |
| `get_devices()` | The water heaters on the account |
| `get_status(device_id)` | Temperature, target, heating, modes and electric readings |
| `has_energy_meter(device_id)` | Whether the device measures its electric current |
| `turn_on(device_id, temperature)` | Heat to a temperature, or change the target |
| `turn_off(device_id)` | Stop heating |
| `turn_on_fixed_temperature(device_id, temperature)` | Keep the water at a temperature |
| `turn_off_fixed_temperature(device_id)` | Stop keeping the water at a temperature |
| `turn_on_sabbath_mode(device_id)` | Turn Sabbath mode on |
| `turn_off_sabbath_mode(device_id)` | Turn Sabbath mode off |

`estimated_end_time` is a local time without a date, because that is all Dolphin sends.

## Errors

Every error is a `DolphinError`:

- `DolphinConnectionError`: Dolphin can't be reached, or didn't answer within 10 seconds.
  A command may still have worked.
- `DolphinAuthError`: the API key was rejected, or the device is not on the account.
  - `DolphinLoginError`: the user name or password was rejected.
- `DolphinResponseError`: Dolphin answered with an error or with unexpected data.
  - `DolphinDeviceOfflineError`: Dolphin can't reach the device.

## Development

```bash
pip install -e . --group dev
ruff check . && ruff format --check . && mypy && pytest --cov=dolphin_boiler_api
```

## Releasing

1. Set the version in `pyproject.toml` and update `CHANGELOG.md`.
2. Publish a GitHub release with the tag `v<version>`. The release workflow runs all
   checks and publishes to PyPI.
