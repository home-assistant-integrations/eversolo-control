"""Tests for the options flow (turn-on action)."""

from __future__ import annotations

from unittest.mock import MagicMock

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eversolo_control.const import CONF_TURN_ON_ACTION

from .conftest import MEDIA_PLAYER, setup_entry

IR_ACTION = [
    {
        "action": "remote.send_command",
        "target": {"entity_id": "remote.living_room_ir"},
        "data": {"command": "eversolo_power"},
    }
]


def _turn_on_supported(hass: HomeAssistant) -> bool:
    state = hass.states.get(MEDIA_PLAYER)
    assert state is not None
    return bool(state.attributes["supported_features"] & MediaPlayerEntityFeature.TURN_ON)


async def test_options_store_reload_and_clear(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    await setup_entry(hass, mock_config_entry)
    assert not _turn_on_supported(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TURN_ON_ACTION: IR_ACTION}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {CONF_TURN_ON_ACTION: IR_ACTION}
    # The entry was reloaded, so the media player now offers TURN_ON.
    assert _turn_on_supported(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert mock_config_entry.options == {}
    assert not _turn_on_supported(hass)
