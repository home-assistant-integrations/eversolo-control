"""Base entity for the Eversolo DMP-Ax integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from eversolo_api import EversoloClient, EversoloError
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_MAC, DOMAIN
from .coordinator import EversoloCoordinator


class EversoloEntity(CoordinatorEntity[EversoloCoordinator]):
    """Common device info, unique IDs and command handling."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EversoloCoordinator, key: str | None = None) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        unique_id = entry.unique_id
        assert unique_id is not None
        self._attr_unique_id = f"{unique_id}_{key}" if key else unique_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, unique_id)},
            connections={(dr.CONNECTION_NETWORK_MAC, entry.data[CONF_MAC])},
        )

    @property
    def client(self) -> EversoloClient:
        return self.coordinator.client

    @property
    def is_device_on(self) -> bool:
        return self.coordinator.is_on

    async def _async_command(
        self, command: Callable[[], Awaitable[Any]], *, refresh: bool = True
    ) -> None:
        """Run ``command`` against an on device and map client errors."""
        if not self.is_device_on:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="device_off")
        try:
            await command()
        except EversoloError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        if refresh:
            await self.coordinator.async_request_refresh()


class EversoloOnlyWhenOnEntity(EversoloEntity):
    """An entity that can only act while the device is on."""

    @property
    def available(self) -> bool:
        return super().available and self.is_device_on
