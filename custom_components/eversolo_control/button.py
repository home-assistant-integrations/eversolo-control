"""Buttons for Eversolo DMP-Ax streamers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from eversolo_api import EversoloClient, PowerAction
from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EversoloConfigEntry, EversoloCoordinator
from .entity import EversoloOnlyWhenOnEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class EversoloButtonDescription(ButtonEntityDescription):
    press_fn: Callable[[EversoloClient], Awaitable[None]]


BUTTONS: tuple[EversoloButtonDescription, ...] = (
    EversoloButtonDescription(
        key="reboot",
        translation_key="reboot",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda client: client.reboot(),
    ),
    EversoloButtonDescription(
        key="screen",
        translation_key="screen",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda client: client.set_power_option(PowerAction.SCREEN),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EversoloConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(EversoloButton(coordinator, description) for description in BUTTONS)


class EversoloButton(EversoloOnlyWhenOnEntity, ButtonEntity):
    """A device action button."""

    entity_description: EversoloButtonDescription

    def __init__(
        self, coordinator: EversoloCoordinator, description: EversoloButtonDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        await self._async_command(lambda: self.entity_description.press_fn(self.client))
