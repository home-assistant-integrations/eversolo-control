"""Tests for the select, button and sensor platforms."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from eversolo_api import EversoloConnectionError, PowerAction
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.components.select import (
    ATTR_OPTION,
    SERVICE_SELECT_OPTION,
)
from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import audio_io, music_state, set_device_off, setup_entry

SELECT = "select.dmp_a6_audio_output"
INPUT_SELECT = "select.dmp_a6_audio_input"
REBOOT = "button.dmp_a6_reboot"
SCREEN = "button.dmp_a6_screen"
DECODER = "sensor.dmp_a6_output_decoder"
SAMPLE_RATE = "sensor.dmp_a6_output_sample_rate"
BIT_DEPTH = "sensor.dmp_a6_output_bit_depth"


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


@pytest.fixture
async def off_integration(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> MockConfigEntry:
    set_device_off(mock_client)
    return await setup_entry(hass, mock_config_entry)


# ---------------------------------------------------------------- select


async def test_output_select(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    state = hass.states.get(SELECT)
    assert state is not None
    assert state.name == "DMP-A6 Audio output"
    assert state.state == "XLR/RCA"
    assert state.attributes["options"] == ["BAL-XLR", "Analog-RCA", "XLR/RCA"]

    mock_client.get_audio_io.return_value = audio_io(outputIndex=0)
    await hass.services.async_call(
        SELECT_DOMAIN,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: SELECT, ATTR_OPTION: "BAL-XLR"},
        blocking=True,
    )
    mock_client.set_output.assert_awaited_once_with("XLR")
    await init_integration.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, SELECT) == "BAL-XLR"


async def test_output_select_unavailable_while_off(
    hass: HomeAssistant, off_integration: MockConfigEntry
) -> None:
    assert _state(hass, SELECT) == STATE_UNAVAILABLE


async def test_output_select_unknown_option(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: SELECT, ATTR_OPTION: "HDMI"},
            blocking=True,
        )
    mock_client.set_output.assert_not_called()


async def test_input_select(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    state = hass.states.get(INPUT_SELECT)
    assert state is not None
    assert state.name == "DMP-A6 Audio input"
    assert state.state == "Optischer Eingang"
    assert state.attributes["options"] == [
        "Interner Player",
        "Bluetooth-Eingang",
        "USB-C-Eingang",
        "Optischer Eingang",
        "Koaxialer Eingang",
    ]

    mock_client.get_audio_io.return_value = audio_io(inputIndex=4)
    await hass.services.async_call(
        SELECT_DOMAIN,
        SERVICE_SELECT_OPTION,
        {ATTR_ENTITY_ID: INPUT_SELECT, ATTR_OPTION: "Koaxialer Eingang"},
        blocking=True,
    )
    mock_client.set_input.assert_awaited_once_with("RCA")
    await init_integration.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, INPUT_SELECT) == "Koaxialer Eingang"


async def test_input_select_unknown_option(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: INPUT_SELECT, ATTR_OPTION: "Phono"},
            blocking=True,
        )
    mock_client.set_input.assert_not_called()


async def test_input_select_unavailable_while_off(
    hass: HomeAssistant, off_integration: MockConfigEntry
) -> None:
    assert _state(hass, INPUT_SELECT) == STATE_UNAVAILABLE


# ---------------------------------------------------------------- buttons


async def test_buttons(
    hass: HomeAssistant,
    mock_client: MagicMock,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    for entity_id in (REBOOT, SCREEN):
        entry = entity_registry.async_get(entity_id)
        assert entry is not None
        assert entry.entity_category is EntityCategory.CONFIG
    reboot_state = hass.states.get(REBOOT)
    assert reboot_state is not None
    assert reboot_state.attributes["device_class"] == "restart"

    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: REBOOT}, blocking=True
    )
    mock_client.reboot.assert_awaited_once()

    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SCREEN}, blocking=True
    )
    mock_client.set_power_option.assert_awaited_once_with(PowerAction.SCREEN)


async def test_buttons_unavailable_while_off(
    hass: HomeAssistant, off_integration: MockConfigEntry
) -> None:
    assert _state(hass, REBOOT) == STATE_UNAVAILABLE
    assert _state(hass, SCREEN) == STATE_UNAVAILABLE


async def test_button_error(
    hass: HomeAssistant, mock_client: MagicMock, init_integration: MockConfigEntry
) -> None:
    mock_client.reboot.side_effect = EversoloConnectionError("gone")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: REBOOT}, blocking=True
        )


# ---------------------------------------------------------------- sensors


async def test_sensors_disabled_by_default(
    hass: HomeAssistant, init_integration: MockConfigEntry, entity_registry: er.EntityRegistry
) -> None:
    for entity_id in (DECODER, SAMPLE_RATE, BIT_DEPTH):
        entry = entity_registry.async_get(entity_id)
        assert entry is not None
        assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert entry.entity_category is EntityCategory.DIAGNOSTIC


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensor_values(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_client.get_music_state.return_value = music_state(
        output={"outPutDecodec": "PCM", "outPutSampleRate": 48000, "outPutBits": 24}
    )
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, DECODER) == "PCM"
    rate = hass.states.get(SAMPLE_RATE)
    assert rate is not None
    assert rate.state == "48000"
    assert rate.attributes["unit_of_measurement"] == "Hz"
    assert _state(hass, BIT_DEPTH) == "24"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensor_zero_bits_is_unknown(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    # The DMP-A6 fixture reports outPutBits 0.
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, BIT_DEPTH) == STATE_UNKNOWN


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_sensors_unavailable_while_off(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    set_device_off(mock_client)
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, DECODER) == STATE_UNAVAILABLE
