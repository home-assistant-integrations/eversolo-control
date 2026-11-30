"""Audio output select for Eversolo DMP-Ax streamers."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import EversoloConfigEntry, EversoloCoordinator
from .entity import EversoloOnlyWhenOnEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EversoloConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([EversoloOutputSelect(entry.runtime_data.coordinator)])


class EversoloOutputSelect(EversoloOnlyWhenOnEntity, SelectEntity):
    """Select the audio output port (XLR, RCA, ...)."""

    _attr_translation_key = "audio_output"

    def __init__(self, coordinator: EversoloCoordinator) -> None:
        super().__init__(coordinator, "audio_output")

    @property
    def options(self) -> list[str]:
        return self.coordinator.data.output_names if self.coordinator.data else []

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data
        if data is None or data.audio_io is None:
            return None
        current = data.audio_io.current_output
        return current.name if current else None

    async def async_select_option(self, option: str) -> None:
        data = self.coordinator.data
        match = next((o for o in data.outputs if o.name == option), None) if data else None
        if match is None or match.tag is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_output",
                translation_placeholders={"output": option},
            )
        tag = match.tag
        await self._async_command(lambda: self.client.set_output(tag))
