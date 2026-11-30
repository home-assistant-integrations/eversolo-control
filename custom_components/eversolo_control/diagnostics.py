"""Diagnostics for the Eversolo DMP-Ax integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .const import CONF_MAC
from .coordinator import EversoloConfigEntry

TO_REDACT = {CONF_HOST, CONF_MAC, "ip", "net_mac", "wif_mac", "duuid", "unique_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EversoloConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    device_info = coordinator.device_info
    return async_redact_data(
        {
            "entry": {
                "title": entry.title,
                "unique_id": entry.unique_id,
                "data": dict(entry.data),
                "options": dict(entry.options),
            },
            "coordinator": {
                "last_update_success": coordinator.last_update_success,
                "is_on": data.is_on if data else None,
                "boot_window_active": coordinator.boot_window_active,
                "music_state": data.music.raw if data and data.music else None,
                "audio_io": data.audio_io.raw if data and data.audio_io else None,
            },
            "device_info": device_info.raw if device_info else None,
        },
        TO_REDACT,
    )
