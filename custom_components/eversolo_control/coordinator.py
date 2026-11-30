"""Polling coordinator for the Eversolo DMP-A6 integration."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field, replace
from datetime import datetime

from eversolo_api import (
    AudioInput,
    AudioIOState,
    AudioOutput,
    DeviceInfo,
    EversoloClient,
    EversoloConnectionError,
    EversoloError,
    EversoloResponseError,
    EversoloTimeoutError,
    MusicState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    BOOT_WINDOW,
    DOMAIN,
    SCAN_INTERVAL_BOOT,
    SCAN_INTERVAL_OFF,
    SCAN_INTERVAL_ON,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class EversoloData:
    """Snapshot of the device state."""

    is_on: bool
    music: MusicState | None = None
    audio_io: AudioIOState | None = None
    inputs: tuple[AudioInput, ...] = ()
    outputs: tuple[AudioOutput, ...] = ()
    updated_at: datetime = field(default_factory=dt_util.utcnow)

    @property
    def input_names(self) -> list[str]:
        return [item.name for item in self.inputs if item.name]

    @property
    def output_names(self) -> list[str]:
        return [item.name for item in self.outputs if item.name]


@dataclass(slots=True)
class EversoloRuntimeData:
    """Objects shared by the platforms of one config entry."""

    client: EversoloClient
    coordinator: EversoloCoordinator


type EversoloConfigEntry = ConfigEntry[EversoloRuntimeData]


class EversoloCoordinator(DataUpdateCoordinator[EversoloData]):
    """Polls music state and audio I/O; an unreachable device counts as off."""

    config_entry: EversoloConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: EversoloConfigEntry, client: EversoloClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL_OFF,
        )
        self.client = client
        self.device_info: DeviceInfo | None = None
        self._boot_deadline: datetime | None = None
        self._inputs: tuple[AudioInput, ...] = ()
        self._outputs: tuple[AudioOutput, ...] = ()
        self._was_on: bool | None = None

    @property
    def is_on(self) -> bool:
        return self.data is not None and self.data.is_on

    @property
    def boot_window_active(self) -> bool:
        return self._boot_deadline is not None

    async def _async_update_data(self) -> EversoloData:
        try:
            music, audio_io = await asyncio.gather(
                self.client.get_music_state(), self.client.get_audio_io()
            )
        except (EversoloConnectionError, EversoloTimeoutError) as err:
            self._set_power_state(False, err)
            return self._off_data()
        except EversoloResponseError as err:
            raise UpdateFailed(f"Unexpected response from device: {err}") from err

        if audio_io.inputs:
            self._inputs = audio_io.inputs
        if audio_io.outputs:
            self._outputs = audio_io.outputs
        self._set_power_state(True)
        if self.device_info is None:
            await self._async_update_device_info()
        return EversoloData(
            is_on=True,
            music=music,
            audio_io=audio_io,
            inputs=self._inputs,
            outputs=self._outputs,
        )

    def _off_data(self) -> EversoloData:
        return EversoloData(is_on=False, inputs=self._inputs, outputs=self._outputs)

    def _set_power_state(self, is_on: bool, err: Exception | None = None) -> None:
        if is_on:
            self._boot_deadline = None
            self.update_interval = SCAN_INTERVAL_ON
        elif self._boot_deadline is not None and dt_util.utcnow() < self._boot_deadline:
            self.update_interval = SCAN_INTERVAL_BOOT
        else:
            if self._boot_deadline is not None:
                _LOGGER.debug(
                    "Turn-on action ran, but the device did not answer within %s",
                    BOOT_WINDOW,
                )
            self._boot_deadline = None
            self.update_interval = SCAN_INTERVAL_OFF

        if is_on != self._was_on:
            if is_on:
                _LOGGER.debug("Device is on")
            else:
                _LOGGER.debug("Device is off (%s)", err)
            self._was_on = is_on

    async def _async_update_device_info(self) -> None:
        """Fetch firmware once and store it in the device registry."""
        try:
            info = await self.client.get_device_info()
        except EversoloError as err:
            _LOGGER.debug("Could not read device info: %s", err)
            return
        self.device_info = info
        registry = dr.async_get(self.hass)
        unique_id = self.config_entry.unique_id
        assert unique_id is not None
        device = registry.async_get_device_by_identifier(
            (DOMAIN, unique_id), self.config_entry.entry_id
        )
        if device is not None and info.firmware and device.sw_version != info.firmware:
            registry.async_update_device(device.id, sw_version=info.firmware)

    async def async_start_boot_window(self) -> None:
        """Poll quickly for a while after the turn-on action ran."""
        self._boot_deadline = dt_util.utcnow() + BOOT_WINDOW
        self.update_interval = SCAN_INTERVAL_BOOT
        await self.async_request_refresh()

    def mark_off(self) -> None:
        """Report the device as off right after a successful power-off."""
        self._boot_deadline = None
        self._set_power_state(False)
        base = self.data if self.data is not None else self._off_data()
        self.async_set_updated_data(
            replace(base, is_on=False, music=None, audio_io=None, updated_at=dt_util.utcnow())
        )
