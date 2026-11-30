"""Tests for the config and options flows."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from eversolo_api import EversoloConnectionError, EversoloResponseError, EversoloTimeoutError
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eversolo_control.const import (
    CONF_DEVICE_NAME,
    CONF_MAC,
    CONF_MODEL,
    DOMAIN,
)

from .conftest import HOST, MAC, device_info


@pytest.fixture(autouse=True)
def no_setup() -> object:
    with patch("custom_components.eversolo_control.async_setup_entry", return_value=True) as m:
        yield m


async def test_user_success(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "DMP-A6"
    assert result["result"].unique_id == MAC
    assert result["data"] == {
        CONF_HOST: HOST,
        CONF_PORT: 9529,
        CONF_MAC: MAC,
        CONF_MODEL: "DMP-A6",
        CONF_DEVICE_NAME: "DMP-A6",
    }


async def test_user_mac_is_normalized(hass: HomeAssistant, mock_client: MagicMock) -> None:
    mock_client.get_device_info.return_value = device_info(net_mac="80-0A-80-00-00-01")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["result"].unique_id == MAC


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (EversoloConnectionError("x"), "cannot_connect"),
        (EversoloTimeoutError("x"), "cannot_connect"),
        (EversoloResponseError("x"), "invalid_response"),
    ],
)
async def test_user_errors(
    hass: HomeAssistant, mock_client: MagicMock, error: Exception, expected: str
) -> None:
    mock_client.get_device_info.side_effect = error
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}

    # Recovers once the device answers.
    mock_client.get_device_info.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_no_mac(hass: HomeAssistant, mock_client: MagicMock) -> None:
    mock_client.get_device_info.return_value = device_info(net_mac=None)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_mac"


async def test_user_already_configured_updates_host(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.99"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == "192.168.1.99"


async def test_reconfigure_same_device(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.77", CONF_PORT: 9529}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_HOST] == "192.168.1.77"


async def test_reconfigure_other_device(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    mock_client.get_device_info.return_value = device_info(net_mac="80:0a:80:00:00:02")
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.77", CONF_PORT: 9529}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert mock_config_entry.data[CONF_HOST] == HOST


async def test_reconfigure_cannot_connect(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    mock_client.get_device_info.side_effect = EversoloConnectionError("x")
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.77", CONF_PORT: 9529}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
