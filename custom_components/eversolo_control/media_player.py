"""Media player for Eversolo DMP-Ax streamers."""

from __future__ import annotations

import logging
from datetime import datetime

import probatio
from eversolo_api import Key, LoopMode, MusicState, PlaybackState
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.script import Script

from .const import CONF_TURN_ON_ACTION, DOMAIN
from .coordinator import EversoloConfigEntry, EversoloCoordinator
from .entity import EversoloEntity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1

BASE_FEATURES = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.SEEK
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.REPEAT_SET
    | MediaPlayerEntityFeature.SHUFFLE_SET
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.TURN_OFF
)

LOOP_TO_REPEAT: dict[LoopMode, RepeatMode] = {
    LoopMode.LIST_LOOP: RepeatMode.ALL,
    LoopMode.SINGLE_LOOP: RepeatMode.ONE,
    LoopMode.SEQUENTIAL: RepeatMode.OFF,
    LoopMode.SHUFFLE: RepeatMode.OFF,
}
REPEAT_TO_LOOP: dict[RepeatMode, LoopMode] = {
    RepeatMode.ALL: LoopMode.LIST_LOOP,
    RepeatMode.ONE: LoopMode.SINGLE_LOOP,
    RepeatMode.OFF: LoopMode.SEQUENTIAL,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EversoloConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([EversoloMediaPlayer(entry.runtime_data.coordinator)])


def _ms_to_s(value: int | None) -> int | None:
    return None if value is None else value // 1000


class EversoloMediaPlayer(EversoloEntity, MediaPlayerEntity):
    """The Eversolo streamer as a media player."""

    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER

    def __init__(self, coordinator: EversoloCoordinator) -> None:
        super().__init__(coordinator)
        self._turn_on_script = self._build_turn_on_script(coordinator)

    @staticmethod
    def _build_turn_on_script(coordinator: EversoloCoordinator) -> Script | None:
        entry = coordinator.config_entry
        action = entry.options.get(CONF_TURN_ON_ACTION)
        if not action:
            return None
        try:
            sequence = cv.SCRIPT_SCHEMA(action)
        except probatio.Invalid as err:
            _LOGGER.error("Invalid turn-on action for %s: %s", entry.title, err)
            return None
        return Script(coordinator.hass, sequence, f"{entry.title} turn on", DOMAIN)

    # ------------------------------------------------------------------ state

    @property
    def _music(self) -> MusicState | None:
        data = self.coordinator.data
        return data.music if data is not None and data.is_on else None

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        if self._turn_on_script is not None:
            return BASE_FEATURES | MediaPlayerEntityFeature.TURN_ON
        return BASE_FEATURES

    @property
    def state(self) -> MediaPlayerState:
        if not self.is_device_on:
            return MediaPlayerState.OFF
        music = self._music
        if music is not None and music.state is PlaybackState.PLAYING:
            return MediaPlayerState.PLAYING
        if music is not None and music.state is PlaybackState.PAUSED:
            return MediaPlayerState.PAUSED
        return MediaPlayerState.IDLE

    @property
    def media_content_type(self) -> MediaType | None:
        return MediaType.MUSIC if self.is_device_on else None

    @property
    def media_title(self) -> str | None:
        music = self._music
        return music.track.title if music and music.track else None

    @property
    def media_artist(self) -> str | None:
        music = self._music
        return music.track.artist if music and music.track else None

    @property
    def media_album_name(self) -> str | None:
        music = self._music
        return music.track.album if music and music.track else None

    @property
    def media_duration(self) -> int | None:
        music = self._music
        return _ms_to_s(music.duration_ms) if music else None

    @property
    def media_position(self) -> int | None:
        music = self._music
        return _ms_to_s(music.position_ms) if music else None

    @property
    def media_position_updated_at(self) -> datetime | None:
        if self._music is None:
            return None
        return self.coordinator.data.updated_at

    @property
    def volume_level(self) -> float | None:
        music = self._music
        return music.volume.level if music and music.volume else None

    @property
    def is_volume_muted(self) -> bool | None:
        music = self._music
        return music.volume.is_muted if music and music.volume else None

    @property
    def repeat(self) -> RepeatMode | None:
        music = self._music
        if music is None or music.loop_mode is None:
            return None
        return LOOP_TO_REPEAT[music.loop_mode]

    @property
    def shuffle(self) -> bool | None:
        music = self._music
        if music is None or music.loop_mode is None:
            return None
        return music.loop_mode is LoopMode.SHUFFLE

    @property
    def source_list(self) -> list[str] | None:
        names = self.coordinator.data.input_names if self.coordinator.data else []
        return names or None

    @property
    def source(self) -> str | None:
        data = self.coordinator.data
        if data is None or not data.is_on or data.audio_io is None:
            return None
        current = data.audio_io.current_input
        return current.name if current else None

    # ------------------------------------------------------------------ power

    async def async_turn_on(self) -> None:
        if self.is_device_on:
            return  # IR power codes often toggle: never send while on.
        if self._turn_on_script is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="turn_on_failed",
                translation_placeholders={"error": "no turn-on action configured"},
            )
        try:
            await self._turn_on_script.async_run(
                run_variables={"entity_id": self.entity_id}, context=self._context
            )
        except Exception as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="turn_on_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_start_boot_window()

    async def async_turn_off(self) -> None:
        if not self.is_device_on:
            return
        await self._async_command(self.client.power_off, refresh=False)
        self.coordinator.mark_off()

    # ------------------------------------------------------------------ transport

    async def async_media_play(self) -> None:
        if self.state is MediaPlayerState.PLAYING:
            return
        await self._async_command(self.client.play_pause)

    async def async_media_pause(self) -> None:
        if self.is_device_on and self.state is not MediaPlayerState.PLAYING:
            return
        await self._async_command(self.client.play_pause)

    async def async_media_play_pause(self) -> None:
        await self._async_command(self.client.play_pause)

    async def async_media_stop(self) -> None:
        await self._async_command(lambda: self.client.send_key(Key.MEDIA_STOP))

    async def async_media_next_track(self) -> None:
        await self._async_command(self.client.next_track)

    async def async_media_previous_track(self) -> None:
        await self._async_command(self.client.previous_track)

    async def async_media_seek(self, position: float) -> None:
        await self._async_command(lambda: self.client.seek_music(int(position * 1000)))

    # ------------------------------------------------------------------ volume

    async def async_volume_up(self) -> None:
        await self._async_command(self.client.volume_up)

    async def async_volume_down(self) -> None:
        await self._async_command(self.client.volume_down)

    async def async_mute_volume(self, mute: bool) -> None:
        if self.is_device_on and self.is_volume_muted == mute:
            return
        await self._async_command(self.client.toggle_mute)

    # ------------------------------------------------------------------ loop mode

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        mode = REPEAT_TO_LOOP[repeat]
        await self._async_command(lambda: self.client.set_loop_mode(mode))

    async def async_set_shuffle(self, shuffle: bool) -> None:
        mode = LoopMode.SHUFFLE if shuffle else LoopMode.SEQUENTIAL
        await self._async_command(lambda: self.client.set_loop_mode(mode))

    # ------------------------------------------------------------------ source

    async def async_select_source(self, source: str) -> None:
        data = self.coordinator.data
        match = next((i for i in data.inputs if i.name == source), None) if data else None
        if match is None or match.tag is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_source",
                translation_placeholders={"source": source},
            )
        tag = match.tag
        await self._async_command(lambda: self.client.set_input(tag))
