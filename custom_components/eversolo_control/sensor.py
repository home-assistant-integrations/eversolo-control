"""Diagnostic output sensors for Eversolo DMP-Ax streamers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from eversolo_api import PlaybackOutputInfo
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfFrequency
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EversoloConfigEntry, EversoloCoordinator
from .entity import EversoloOnlyWhenOnEntity

PARALLEL_UPDATES = 0


def _nonzero(value: int | None) -> int | None:
    return value or None


@dataclass(frozen=True, kw_only=True)
class EversoloSensorDescription(SensorEntityDescription):
    value_fn: Callable[[PlaybackOutputInfo], str | int | None]


SENSORS: tuple[EversoloSensorDescription, ...] = (
    EversoloSensorDescription(
        key="output_decoder",
        translation_key="output_decoder",
        value_fn=lambda out: out.decoder or None,
    ),
    EversoloSensorDescription(
        key="output_sample_rate",
        translation_key="output_sample_rate",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        value_fn=lambda out: _nonzero(out.sample_rate_hz),
    ),
    EversoloSensorDescription(
        key="output_bit_depth",
        translation_key="output_bit_depth",
        native_unit_of_measurement="bit",
        value_fn=lambda out: _nonzero(out.bits),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EversoloConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(EversoloSensor(coordinator, description) for description in SENSORS)


class EversoloSensor(EversoloOnlyWhenOnEntity, SensorEntity):
    """Format of the audio stream the device outputs."""

    entity_description: EversoloSensorDescription
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(
        self, coordinator: EversoloCoordinator, description: EversoloSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | int | None:
        data = self.coordinator.data
        if data is None or data.music is None or data.music.output is None:
            return None
        return self.entity_description.value_fn(data.music.output)
