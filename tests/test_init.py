"""Tests for setup, unload, coordinator, device registry and diagnostics."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from unittest.mock import MagicMock, patch

from eversolo_api import EversoloConnectionError, EversoloResponseError, EversoloTimeoutError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, STATE_OFF, STATE_PLAYING, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eversolo_control.const import (
    DOMAIN,
    SCAN_INTERVAL_OFF,
    SCAN_INTERVAL_ON,
)
from custom_components.eversolo_control.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import (
    HOST,
    MAC,
    MEDIA_PLAYER,
    device_info,
    music_state,
    poll,
    set_device_off,
    set_device_on,
    setup_entry,
)


async def test_manifest(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    assert integration.domain == "eversolo_control"
    assert integration.config_flow is True
    assert integration.manifest["iot_class"] == "local_polling"
    assert integration.manifest["integration_type"] == "device"
    (req,) = [r for r in integration.requirements if r.startswith("eversolo-api")]
    match = re.fullmatch(
        r"eversolo-api@git\+https://github\.com/home-assistant-integrations/eversolo-api"
        r"@([0-9a-f]{40})",
        req,
    )
    assert match, req
    # The dev environment must test against the same commit HA installs.
    pyproject = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())
    assert pyproject["tool"]["uv"]["sources"]["eversolo-api"]["rev"] == match.group(1)


async def test_setup_while_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    set_device_off(mock_client)
    entry = await setup_entry(hass, mock_config_entry)
    assert entry.state is ConfigEntryState.LOADED

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, MAC), mock_config_entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "Eversolo"
    assert device.model == "DMP-A6"
    assert device.name == "DMP-A6"
    assert (dr.CONNECTION_NETWORK_MAC, MAC) in device.connections
    assert device.sw_version is None

    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_OFF
    assert entry.runtime_data.coordinator.update_interval == SCAN_INTERVAL_OFF


async def test_firmware_filled_in_later(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    set_device_off(mock_client)
    await setup_entry(hass, mock_config_entry)

    set_device_on(mock_client)
    await poll(hass, mock_config_entry)

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, MAC), mock_config_entry.entry_id
    )
    assert device is not None
    assert device.sw_version == "v1.6.40"
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_PLAYING


async def test_interval_follows_power_state(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
) -> None:
    coordinator = init_integration.runtime_data.coordinator
    assert coordinator.is_on
    assert coordinator.update_interval == SCAN_INTERVAL_ON

    mock_client.get_music_state.side_effect = EversoloTimeoutError("x")
    await poll(hass, init_integration)
    assert not coordinator.is_on
    assert coordinator.update_interval == SCAN_INTERVAL_OFF
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_OFF


async def test_last_known_sources_kept(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
) -> None:
    set_device_off(mock_client)
    await poll(hass, init_integration)
    data = init_integration.runtime_data.coordinator.data
    assert not data.is_on
    assert data.input_names[:2] == ["Interner Player", "Bluetooth-Eingang"]
    assert data.output_names == ["BAL-XLR", "Analog-RCA", "XLR/RCA"]
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert "Optischer Eingang" in state.attributes["source_list"]


async def test_connection_error_is_off_not_unavailable(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
) -> None:
    mock_client.get_audio_io.side_effect = EversoloConnectionError("x")
    await poll(hass, init_integration)
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_OFF


async def test_response_error_is_unavailable(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
) -> None:
    mock_client.get_music_state.side_effect = EversoloResponseError("garbage")
    await poll(hass, init_integration)
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE

    mock_client.get_music_state.side_effect = None
    await poll(hass, init_integration)
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    assert state.state == STATE_PLAYING


async def test_unload(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    assert await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()
    assert init_integration.state is ConfigEntryState.NOT_LOADED
    mock_client.close.assert_not_called()


async def test_diagnostics_redacted(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    diag = await async_get_config_entry_diagnostics(hass, init_integration)
    text = json.dumps(diag)
    assert diag["coordinator"]["is_on"] is True
    assert diag["device_info"]["firmware"] == "v1.6.40"
    assert diag["coordinator"]["music_state"]["playingMusic"]["title"] == "The Model"
    for secret in (MAC, HOST, device_info().ip or "", "80:0a:80"):
        assert secret not in text


async def test_address_change_during_setup_reaches_client(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A new address stored while setup still waits on the old one must not be lost.

    Discovery updates the entry, but Home Assistant only reloads entries that are
    loaded; during setup the update was stored and the client kept the old address.
    """
    new_host = "192.168.1.77"
    calls = 0

    async def get_music_state() -> object:
        nonlocal calls
        calls += 1
        if calls == 1:
            # What the zeroconf flow does while the first refresh hangs on the old IP.
            hass.config_entries.async_update_entry(
                mock_config_entry, data={**mock_config_entry.data, CONF_HOST: new_host}
            )
            raise EversoloTimeoutError("old address")
        return music_state()

    mock_client.get_music_state.side_effect = get_music_state
    with patch(
        "custom_components.eversolo_control.EversoloClient", return_value=mock_client
    ) as client_cls:
        mock_config_entry.add_to_hass(hass)
        # The result is not asserted: the reload this test expects is already
        # under way when the first setup reports its state.
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert client_cls.call_count == 2
    assert client_cls.call_args.args[:2] == (new_host, 9529)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(MEDIA_PLAYER).state == STATE_PLAYING


async def test_unrelated_entry_update_does_not_reload(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    coordinator = init_integration.runtime_data.coordinator
    hass.config_entries.async_update_entry(init_integration, title="Wohnzimmer")
    await hass.async_block_till_done()
    assert init_integration.runtime_data.coordinator is coordinator
