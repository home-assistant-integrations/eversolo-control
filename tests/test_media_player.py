"""Tests for the media player entity."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

import pytest
from eversolo_api import EversoloTimeoutError, Key, LoopMode
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    ATTR_MEDIA_REPEAT,
    ATTR_MEDIA_SEEK_POSITION,
    ATTR_MEDIA_SHUFFLE,
    ATTR_MEDIA_VOLUME_MUTED,
    SERVICE_SELECT_SOURCE,
    MediaPlayerEntityFeature,
    RepeatMode,
)
from homeassistant.components.media_player import (
    DOMAIN as MP_DOMAIN,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_MEDIA_NEXT_TRACK,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_PLAY,
    SERVICE_MEDIA_PLAY_PAUSE,
    SERVICE_MEDIA_PREVIOUS_TRACK,
    SERVICE_MEDIA_SEEK,
    SERVICE_MEDIA_STOP,
    SERVICE_REPEAT_SET,
    SERVICE_SHUFFLE_SET,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    SERVICE_VOLUME_DOWN,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_UP,
    STATE_IDLE,
    STATE_OFF,
    STATE_PAUSED,
    STATE_PLAYING,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.eversolo_control.const import (
    BOOT_WINDOW,
    CONF_TURN_ON_ACTION,
    SCAN_INTERVAL_BOOT,
    SCAN_INTERVAL_OFF,
    SCAN_INTERVAL_ON,
)

from .conftest import (
    MAC,
    MEDIA_PLAYER,
    music_state,
    poll,
    set_device_off,
    set_device_on,
    setup_entry,
)


async def _call(hass: HomeAssistant, service: str, **data: Any) -> None:
    await hass.services.async_call(
        MP_DOMAIN, service, {ATTR_ENTITY_ID: MEDIA_PLAYER, **data}, blocking=True
    )


def _attrs(hass: HomeAssistant) -> dict[str, Any]:
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    return dict(state.attributes)


def _state(hass: HomeAssistant) -> str:
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    return state.state


@pytest.fixture
async def off_integration(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> MockConfigEntry:
    set_device_off(mock_client)
    return await setup_entry(hass, mock_config_entry)


# ---------------------------------------------------------------- entity


async def test_entity_registered(
    hass: HomeAssistant, init_integration: MockConfigEntry, entity_registry: er.EntityRegistry
) -> None:
    entry = entity_registry.async_get(MEDIA_PLAYER)
    assert entry is not None
    assert entry.unique_id == MAC
    assert _attrs(hass)["device_class"] == "receiver"


# ---------------------------------------------------------------- state


@pytest.mark.parametrize(
    ("code", "expected"),
    [(3, STATE_PLAYING), (4, STATE_PAUSED), (0, STATE_IDLE), (99, STATE_IDLE)],
)
async def test_state_mapping(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    code: int,
    expected: str,
) -> None:
    mock_client.get_music_state.return_value = music_state(state=code)
    await poll(hass, init_integration)
    assert _state(hass) == expected


async def test_metadata(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    mock_client.get_music_state.return_value = music_state(position=61000, duration=222000)
    await poll(hass, init_integration)
    attrs = _attrs(hass)
    assert attrs["media_title"] == "The Model"
    assert attrs["media_artist"] == "Kraftwerk"
    assert attrs["media_album_name"] == "Minimum-Maximum"
    assert attrs["media_content_type"] == "music"
    assert attrs["media_position"] == 61
    assert attrs["media_duration"] == 222
    assert attrs["media_position_updated_at"] is not None


async def test_metadata_none_while_off(
    hass: HomeAssistant, off_integration: MockConfigEntry
) -> None:
    assert _state(hass) == STATE_OFF
    attrs = _attrs(hass)
    for key in ("media_title", "media_artist", "media_position", "volume_level", "source"):
        assert key not in attrs


# ---------------------------------------------------------------- transport


async def test_play_only_when_not_playing(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_MEDIA_PLAY)  # fixture state: playing
    mock_client.play_pause.assert_not_called()

    mock_client.get_music_state.return_value = music_state(state=4)
    await poll(hass, init_integration)
    await _call(hass, SERVICE_MEDIA_PLAY)
    mock_client.play_pause.assert_awaited_once()


async def test_pause_only_when_playing(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_MEDIA_PAUSE)
    mock_client.play_pause.assert_awaited_once()

    mock_client.play_pause.reset_mock()
    mock_client.get_music_state.return_value = music_state(state=4)
    await poll(hass, init_integration)
    await _call(hass, SERVICE_MEDIA_PAUSE)
    mock_client.play_pause.assert_not_called()


@pytest.mark.parametrize(
    ("service", "method"),
    [
        (SERVICE_MEDIA_PLAY_PAUSE, "play_pause"),
        (SERVICE_MEDIA_NEXT_TRACK, "next_track"),
        (SERVICE_MEDIA_PREVIOUS_TRACK, "previous_track"),
        (SERVICE_VOLUME_UP, "volume_up"),
        (SERVICE_VOLUME_DOWN, "volume_down"),
    ],
)
async def test_simple_commands(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    service: str,
    method: str,
) -> None:
    await _call(hass, service)
    getattr(mock_client, method).assert_awaited_once()


async def test_stop_sends_key(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_MEDIA_STOP)
    mock_client.send_key.assert_awaited_once_with(Key.MEDIA_STOP)


async def test_seek(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_MEDIA_SEEK, **{ATTR_MEDIA_SEEK_POSITION: 90.5})
    mock_client.seek_music.assert_awaited_once_with(90500)


@pytest.mark.parametrize(
    ("service", "data"),
    [
        (SERVICE_MEDIA_PLAY, {}),
        (SERVICE_MEDIA_PAUSE, {}),
        (SERVICE_MEDIA_NEXT_TRACK, {}),
        (SERVICE_VOLUME_UP, {}),
        (SERVICE_VOLUME_MUTE, {ATTR_MEDIA_VOLUME_MUTED: True}),
        (SERVICE_SHUFFLE_SET, {ATTR_MEDIA_SHUFFLE: True}),
    ],
)
async def test_commands_while_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    off_integration: MockConfigEntry,
    service: str,
    data: dict[str, Any],
) -> None:
    with pytest.raises(HomeAssistantError, match="switched off"):
        await _call(hass, service, **data)
    for method in ("play_pause", "next_track", "volume_up", "toggle_mute", "set_loop_mode"):
        getattr(mock_client, method).assert_not_called()


async def test_client_error_maps_to_ha_error(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    mock_client.play_pause.side_effect = EversoloTimeoutError("slow")
    with pytest.raises(HomeAssistantError, match="slow"):
        await _call(hass, SERVICE_MEDIA_PLAY_PAUSE)


# ---------------------------------------------------------------- volume


async def test_volume_level_and_features(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    features = _attrs(hass)["supported_features"]
    assert features & MediaPlayerEntityFeature.VOLUME_STEP
    assert features & MediaPlayerEntityFeature.VOLUME_MUTE
    assert not features & MediaPlayerEntityFeature.VOLUME_SET

    mock_client.get_music_state.return_value = music_state(
        volume={"currenttVolume": 30, "minVolume": 0, "maxVolume": 100}
    )
    await poll(hass, init_integration)
    assert _attrs(hass)["volume_level"] == pytest.approx(0.3)


@pytest.mark.parametrize(
    "volume",
    [
        {"currenttVolume": None},
        {"minVolume": 50, "maxVolume": 50},
    ],
)
async def test_volume_level_unknown(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    volume: dict[str, Any],
) -> None:
    mock_client.get_music_state.return_value = music_state(volume=volume)
    await poll(hass, init_integration)
    assert "volume_level" not in _attrs(hass)


async def test_mute_toggles_only_on_change(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: False})
    mock_client.toggle_mute.assert_not_called()

    await _call(hass, SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: True})
    mock_client.toggle_mute.assert_awaited_once()

    mock_client.toggle_mute.reset_mock()
    mock_client.get_music_state.return_value = music_state(volume={"isMute": True})
    await poll(hass, init_integration)
    await _call(hass, SERVICE_VOLUME_MUTE, **{ATTR_MEDIA_VOLUME_MUTED: True})
    mock_client.toggle_mute.assert_not_called()


# ---------------------------------------------------------------- repeat / shuffle


@pytest.mark.parametrize(
    ("loop", "repeat", "shuffle"),
    [
        (LoopMode.LIST_LOOP, RepeatMode.ALL, False),
        (LoopMode.SINGLE_LOOP, RepeatMode.ONE, False),
        (LoopMode.SEQUENTIAL, RepeatMode.OFF, False),
        (LoopMode.SHUFFLE, RepeatMode.OFF, True),
    ],
)
async def test_loop_mode_read(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    loop: LoopMode,
    repeat: RepeatMode,
    shuffle: bool,
) -> None:
    mock_client.get_music_state.return_value = music_state(loopModel=int(loop))
    await poll(hass, init_integration)
    attrs = _attrs(hass)
    assert attrs["repeat"] == repeat
    assert attrs["shuffle"] is shuffle


@pytest.mark.parametrize(
    ("service", "data", "loop"),
    [
        (SERVICE_REPEAT_SET, {ATTR_MEDIA_REPEAT: "all"}, LoopMode.LIST_LOOP),
        (SERVICE_REPEAT_SET, {ATTR_MEDIA_REPEAT: "one"}, LoopMode.SINGLE_LOOP),
        (SERVICE_REPEAT_SET, {ATTR_MEDIA_REPEAT: "off"}, LoopMode.SEQUENTIAL),
        (SERVICE_SHUFFLE_SET, {ATTR_MEDIA_SHUFFLE: True}, LoopMode.SHUFFLE),
        (SERVICE_SHUFFLE_SET, {ATTR_MEDIA_SHUFFLE: False}, LoopMode.SEQUENTIAL),
    ],
)
async def test_loop_mode_write(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    service: str,
    data: dict[str, Any],
    loop: LoopMode,
) -> None:
    await _call(hass, service, **data)
    mock_client.set_loop_mode.assert_awaited_once_with(loop)


# ---------------------------------------------------------------- sources


async def test_sources(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    attrs = _attrs(hass)
    assert attrs["source_list"] == [
        "Interner Player",
        "Bluetooth-Eingang",
        "USB-C-Eingang",
        "Optischer Eingang",
        "Koaxialer Eingang",
    ]
    assert attrs["source"] == "Optischer Eingang"

    await _call(hass, SERVICE_SELECT_SOURCE, **{ATTR_INPUT_SOURCE: "Koaxialer Eingang"})
    mock_client.set_input.assert_awaited_once_with("RCA")


async def test_unknown_source(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError):
        await _call(hass, SERVICE_SELECT_SOURCE, **{ATTR_INPUT_SOURCE: "Phono"})
    mock_client.set_input.assert_not_called()


# ---------------------------------------------------------------- power


IR_ACTION = [{"action": "test.ir_power", "data": {"target": "{{ entity_id }}"}}]


@pytest.fixture
def ir_entry(mock_config_entry: MockConfigEntry) -> MockConfigEntry:
    return MockConfigEntry(
        domain=mock_config_entry.domain,
        title=mock_config_entry.title,
        unique_id=mock_config_entry.unique_id,
        data=dict(mock_config_entry.data),
        options={CONF_TURN_ON_ACTION: IR_ACTION},
    )


async def test_turn_on_not_offered_without_action(
    hass: HomeAssistant, off_integration: MockConfigEntry
) -> None:
    assert not _attrs(hass)["supported_features"] & MediaPlayerEntityFeature.TURN_ON


async def test_turn_on_runs_action_and_boots(
    hass: HomeAssistant,
    mock_client: MagicMock,
    ir_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    calls: list[ServiceCall] = async_mock_service(hass, "test", "ir_power")
    set_device_off(mock_client)
    await setup_entry(hass, ir_entry)
    coordinator = ir_entry.runtime_data.coordinator
    assert _attrs(hass)["supported_features"] & MediaPlayerEntityFeature.TURN_ON

    await _call(hass, SERVICE_TURN_ON)
    assert len(calls) == 1
    assert calls[0].data["target"] == MEDIA_PLAYER
    mock_client.wake.assert_not_called()
    assert _state(hass) == STATE_OFF  # never optimistic
    assert coordinator.update_interval == SCAN_INTERVAL_BOOT

    # Still booting after 35 s: fast polling continues, state stays off.
    freezer.tick(timedelta(seconds=35))
    await poll(hass, ir_entry)
    assert _state(hass) == STATE_OFF
    assert coordinator.update_interval == SCAN_INTERVAL_BOOT

    # Device answers at 40 s.
    set_device_on(mock_client)
    freezer.tick(SCAN_INTERVAL_BOOT)
    await poll(hass, ir_entry)
    assert _state(hass) == STATE_PLAYING
    assert coordinator.update_interval == SCAN_INTERVAL_ON
    assert not coordinator.boot_window_active


async def test_turn_on_ir_missed(
    hass: HomeAssistant,
    mock_client: MagicMock,
    ir_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    async_mock_service(hass, "test", "ir_power")
    set_device_off(mock_client)
    await setup_entry(hass, ir_entry)
    coordinator = ir_entry.runtime_data.coordinator

    await _call(hass, SERVICE_TURN_ON)
    freezer.tick(BOOT_WINDOW + timedelta(seconds=1))
    await poll(hass, ir_entry)
    assert _state(hass) == STATE_OFF
    assert coordinator.update_interval == SCAN_INTERVAL_OFF
    assert not coordinator.boot_window_active


async def test_turn_on_action_fails(
    hass: HomeAssistant, mock_client: MagicMock, ir_entry: MockConfigEntry
) -> None:
    async def _fail(call: ServiceCall) -> None:
        raise HomeAssistantError("IR blaster offline")

    hass.services.async_register("test", "ir_power", _fail)
    set_device_off(mock_client)
    await setup_entry(hass, ir_entry)
    with pytest.raises(HomeAssistantError, match="IR blaster offline"):
        await _call(hass, SERVICE_TURN_ON)


async def test_turn_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
) -> None:
    assert _state(hass) == STATE_PLAYING
    await _call(hass, SERVICE_TURN_OFF)
    mock_client.power_off.assert_awaited_once()
    assert _state(hass) == STATE_OFF

    # The device then drops off the network: stays off, slow polling.
    set_device_off(mock_client)
    await poll(hass, init_integration)
    assert _state(hass) == STATE_OFF
    assert init_integration.runtime_data.coordinator.update_interval == SCAN_INTERVAL_OFF


async def test_turn_off_while_off(
    hass: HomeAssistant, mock_client: MagicMock, off_integration: MockConfigEntry
) -> None:
    await _call(hass, SERVICE_TURN_OFF)
    mock_client.power_off.assert_not_called()


async def test_switched_on_by_physical_remote(
    hass: HomeAssistant,
    mock_client: MagicMock,
    off_integration: MockConfigEntry,
) -> None:
    set_device_on(mock_client)
    await poll(hass, off_integration)
    assert _state(hass) == STATE_PLAYING


async def test_invalid_turn_on_action_is_ignored(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    entry = MockConfigEntry(
        domain=mock_config_entry.domain,
        title=mock_config_entry.title,
        unique_id=mock_config_entry.unique_id,
        data=dict(mock_config_entry.data),
        options={CONF_TURN_ON_ACTION: [{"not_an_action": True}]},
    )
    await setup_entry(hass, entry)
    assert not _attrs(hass)["supported_features"] & MediaPlayerEntityFeature.TURN_ON


async def test_turn_on_while_on_does_nothing(
    hass: HomeAssistant, mock_client: MagicMock, ir_entry: MockConfigEntry
) -> None:
    calls: list[ServiceCall] = async_mock_service(hass, "test", "ir_power")
    await setup_entry(hass, ir_entry)
    assert _state(hass) == STATE_PLAYING
    await _call(hass, SERVICE_TURN_ON)
    assert calls == []
