"""Fixtures for the Eversolo DMP-Ax integration tests."""

from __future__ import annotations

import copy
import json
from collections.abc import Generator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest
from eversolo_api import (
    AudioIOState,
    DeviceInfo,
    EversoloClient,
    EversoloConnectionError,
    MusicState,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eversolo_control.const import (
    CONF_DEVICE_NAME,
    CONF_MAC,
    CONF_MODEL,
    DOMAIN,
)

FIXTURES = Path(__file__).parent / "fixtures"
MAC = "80:0a:80:00:00:01"
HOST = "192.168.1.46"
MEDIA_PLAYER = "media_player.dmp_a6"


def load_json(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def music_state(**overrides: Any) -> MusicState:
    """Build a MusicState from the DMP-A6 fixture with top-level overrides.

    ``volume`` (dict) and ``output`` (dict) are merged into the nested payloads.
    """
    data = copy.deepcopy(load_json("dmp_a6_get_state.json"))
    if volume := overrides.pop("volume", None):
        data["volumeData"].update(volume)
    if output := overrides.pop("output", None):
        data["everSoloPlayInfo"]["everSoloPlayOutputInfo"].update(output)
    if track := overrides.pop("track", None):
        data["playingMusic"].update(track)
    data.update(overrides)
    return MusicState.from_dict(data)


def audio_io(**overrides: Any) -> AudioIOState:
    data = copy.deepcopy(load_json("dmp_a6_get_input_and_output_list.json"))
    data.update(overrides)
    return AudioIOState.from_dict(data)


def device_info(**overrides: Any) -> DeviceInfo:
    data = copy.deepcopy(load_json("dmp_a6_get_model.json"))
    data.update(overrides)
    return DeviceInfo.from_dict(data)


def set_device_off(client: MagicMock) -> None:
    for method in (client.get_music_state, client.get_audio_io, client.get_device_info):
        method.side_effect = EversoloConnectionError("Cannot reach device")


def set_device_on(client: MagicMock) -> None:
    client.get_music_state.side_effect = None
    client.get_audio_io.side_effect = None
    client.get_device_info.side_effect = None


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow loading the custom integration in every test."""


@pytest.fixture
def entity_registry_enabled_by_default() -> Generator[None]:
    """Create entities that are disabled by default as enabled."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default",
        new_callable=PropertyMock,
        return_value=True,
    ):
        yield


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Run one coordinator poll, as the scheduled timer would."""
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


@pytest.fixture
def mock_client() -> Generator[MagicMock]:
    """Patch EversoloClient everywhere it is constructed."""
    client = MagicMock(spec=EversoloClient)
    for name in dir(EversoloClient):
        if name.startswith("_"):
            continue
        attr = getattr(EversoloClient, name)
        if callable(attr):
            setattr(client, name, AsyncMock())
    client.get_device_info.return_value = device_info()
    client.get_music_state.return_value = music_state()
    client.get_audio_io.return_value = audio_io()
    client.set_input.return_value = audio_io()
    client.set_output.return_value = audio_io()
    with (
        patch("custom_components.eversolo_control.EversoloClient", return_value=client),
        patch(
            "custom_components.eversolo_control.config_flow.EversoloClient",
            return_value=client,
        ),
    ):
        yield client


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="DMP-A6",
        unique_id=MAC,
        data={
            CONF_HOST: HOST,
            CONF_PORT: 9529,
            CONF_MAC: MAC,
            CONF_MODEL: "DMP-A6",
            CONF_DEVICE_NAME: "DMP-A6",
        },
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def init_integration(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> MockConfigEntry:
    """Set up the integration with the device on."""
    return await setup_entry(hass, mock_config_entry)
