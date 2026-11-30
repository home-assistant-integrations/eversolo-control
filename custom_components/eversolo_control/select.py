"""Audio input and output selects for Eversolo DMP-Ax streamers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from eversolo_api import AudioInput, AudioIOState, AudioOutput, EversoloClient
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import EversoloConfigEntry, EversoloCoordinator, EversoloData
from .entity import EversoloOnlyWhenOnEntity

PARALLEL_UPDATES = 1

type AudioPort = AudioInput | AudioOutput


@dataclass(frozen=True, kw_only=True)
class EversoloSelectEntityDescription(SelectEntityDescription):
    """Describes one audio port select (input or output)."""

    ports_fn: Callable[[EversoloData], Sequence[AudioPort]]
    current_fn: Callable[[AudioIOState], AudioPort | None]
    select_fn: Callable[[EversoloClient, str], Awaitable[object]]
    error_key: str


SELECTS: tuple[EversoloSelectEntityDescription, ...] = (
    EversoloSelectEntityDescription(
        key="audio_input",
        translation_key="audio_input",
        ports_fn=lambda data: data.inputs,
        current_fn=lambda audio_io: audio_io.current_input,
        select_fn=lambda client, tag: client.set_input(tag),
        error_key="unknown_input",
    ),
    EversoloSelectEntityDescription(
        key="audio_output",
        translation_key="audio_output",
        ports_fn=lambda data: data.outputs,
        current_fn=lambda audio_io: audio_io.current_output,
        select_fn=lambda client, tag: client.set_output(tag),
        error_key="unknown_output",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EversoloConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(EversoloPortSelect(coordinator, description) for description in SELECTS)


class EversoloPortSelect(EversoloOnlyWhenOnEntity, SelectEntity):
    """Select an audio input source or output port by its display name."""

    entity_description: EversoloSelectEntityDescription

    def __init__(
        self, coordinator: EversoloCoordinator, description: EversoloSelectEntityDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    def _ports(self) -> Sequence[AudioPort]:
        data = self.coordinator.data
        return self.entity_description.ports_fn(data) if data else ()

    @property
    def options(self) -> list[str]:
        return [port.name for port in self._ports() if port.name]

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data
        if data is None or data.audio_io is None:
            return None
        current = self.entity_description.current_fn(data.audio_io)
        return current.name if current else None

    async def async_select_option(self, option: str) -> None:
        match = next((port for port in self._ports() if port.name == option), None)
        if match is None or match.tag is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=self.entity_description.error_key,
                translation_placeholders={"option": option},
            )
        tag = match.tag
        select_fn = self.entity_description.select_fn
        await self._async_command(lambda: select_fn(self.client, tag))
