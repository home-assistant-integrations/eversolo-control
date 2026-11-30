"""Constants for the Eversolo DMP-Ax integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from eversolo_api import DEFAULT_PORT as API_DEFAULT_PORT

DOMAIN: Final = "eversolo_control"
MANUFACTURER: Final = "Eversolo"

DEFAULT_PORT: Final = API_DEFAULT_PORT

CONF_MAC: Final = "mac"
CONF_MODEL: Final = "model"
CONF_DEVICE_NAME: Final = "device_name"
CONF_TURN_ON_ACTION: Final = "turn_on_action"

SCAN_INTERVAL_ON: Final = timedelta(seconds=10)
SCAN_INTERVAL_OFF: Final = timedelta(seconds=30)
SCAN_INTERVAL_BOOT: Final = timedelta(seconds=5)
BOOT_WINDOW: Final = timedelta(seconds=120)
