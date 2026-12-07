"""The Eversolo DMP-Ax integration."""

from __future__ import annotations

from eversolo_api import EversoloClient
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_DEVICE_NAME, CONF_MAC, CONF_MODEL, DOMAIN, MANUFACTURER
from .coordinator import EversoloConfigEntry, EversoloCoordinator, EversoloRuntimeData

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.MEDIA_PLAYER,
    Platform.SELECT,
    Platform.SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: EversoloConfigEntry) -> bool:
    """Set up an Eversolo device from a config entry.

    Never raises ConfigEntryNotReady for an unreachable device: a streamer that can
    only be woken by IR is off most of the time, and "off" is a valid state.
    """
    address = (entry.data[CONF_HOST], entry.data[CONF_PORT])
    client = EversoloClient(*address, session=async_get_clientsession(hass))

    assert entry.unique_id is not None
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.unique_id)},
        connections={(dr.CONNECTION_NETWORK_MAC, entry.data[CONF_MAC])},
        manufacturer=MANUFACTURER,
        model=entry.data.get(CONF_MODEL),
        name=entry.data.get(CONF_DEVICE_NAME) or entry.title,
    )

    coordinator = EversoloCoordinator(hass, entry, client)
    await coordinator.async_refresh()
    entry.runtime_data = EversoloRuntimeData(client=client, coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Discovery may store a new address while this setup still waits on the old
    # one (the first refresh can take the full timeout). Home Assistant only
    # reloads loaded entries, so that update would never reach the client.
    if (entry.data[CONF_HOST], entry.data[CONF_PORT]) != address:
        hass.config_entries.async_schedule_reload(entry.entry_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EversoloConfigEntry) -> bool:
    """Unload a config entry. The shared aiohttp session stays open."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
