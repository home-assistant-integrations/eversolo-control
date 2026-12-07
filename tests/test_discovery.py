"""Tests for zeroconf discovery (change add-zeroconf-discovery)."""

from __future__ import annotations

from collections.abc import Generator
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from eversolo_api import EversoloConnectionError, EversoloResponseError, EversoloTimeoutError
from homeassistant.config_entries import SOURCE_USER, SOURCE_ZEROCONF
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eversolo_control.const import (
    CONF_DEVICE_NAME,
    CONF_MAC,
    CONF_MODEL,
    DEFAULT_PORT,
    DOMAIN,
)

from .conftest import HOST, MAC, device_info

UUID = "b65e9e55-0000-0000-0000-000000000000"


@pytest.fixture(autouse=True)
def no_setup() -> Generator[MagicMock]:
    with patch("custom_components.eversolo_control.async_setup_entry", return_value=True) as m:
        yield m


def zeroconf_info(
    addresses: list[str] | None = None,
    port: int | None = DEFAULT_PORT,
    **properties: Any,
) -> ZeroconfServiceInfo:
    """Build discovery data as a DMP-A6 announces it (TXT record trimmed)."""
    ips: list[IPv4Address | IPv6Address] = [ip_address(a) for a in (addresses or [HOST])]
    props: dict[str, Any] = {
        "net_mac": MAC,
        "deviceName": "DMP-A6",
        "name": "DMP-A6",
        "port": str(DEFAULT_PORT),
        "ableRemoteBoot": "false",
        "uuid": UUID,
    }
    props.update(properties)
    return ZeroconfServiceInfo(
        ip_address=ips[0],
        ip_addresses=ips,
        port=port,
        hostname="Android.local.",
        type="_eversolo._tcp.local.",
        name=f"{UUID}._eversolo._tcp.local.",
        properties={k: v for k, v in props.items() if v is not None},
    )


async def _discover(hass: HomeAssistant, info: ZeroconfServiceInfo) -> Any:
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=info
    )


async def test_manifest_declares_zeroconf(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    assert "_eversolo._tcp.local." in (integration.zeroconf or [])


async def test_discovery_confirm_creates_entry(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info())
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "zeroconf_confirm"
    assert result["description_placeholders"] == {"name": "DMP-A6", "host": HOST}
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flows[0]["context"]["title_placeholders"] == {"name": "DMP-A6"}
    mock_client.get_device_info.assert_not_called()

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "DMP-A6"
    assert result["result"].unique_id == MAC
    assert result["data"] == {
        CONF_HOST: HOST,
        CONF_PORT: DEFAULT_PORT,
        CONF_MAC: MAC,
        CONF_MODEL: "DMP-A6",
        CONF_DEVICE_NAME: "DMP-A6",
    }
    mock_client.get_device_info.assert_awaited_once()


async def test_discovery_mac_is_normalized(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(net_mac="80-0A-80-00-00-01"))
    assert result["type"] is FlowResultType.FORM
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flows[0]["context"]["unique_id"] == MAC


async def test_discovery_name_fallbacks(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(deviceName=None, name="Living room"))
    assert result["description_placeholders"]["name"] == "Living room"
    hass.config_entries.flow.async_abort(result["flow_id"])

    result = await _discover(hass, zeroconf_info(deviceName=None, name=None))
    assert result["description_placeholders"]["name"] == "Eversolo"


async def test_discovery_default_port(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(port=None))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["data"][CONF_PORT] == DEFAULT_PORT


async def test_discovery_no_mac(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(net_mac=None))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_mac"
    mock_client.get_device_info.assert_not_called()


async def test_discovery_prefers_ipv4(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(addresses=["2001:db8::46", HOST]))
    assert result["description_placeholders"]["host"] == HOST


async def test_discovery_ipv6_only(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info(addresses=["2001:db8::46"]))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_ipv4"


async def test_discovery_prefers_txt_host(hass: HomeAssistant, mock_client: MagicMock) -> None:
    """The device's own TXT `host` beats the A record of the shared `Android.local` name."""
    result = await _discover(hass, zeroconf_info(addresses=["192.168.1.35"], host=HOST))
    assert result["description_placeholders"]["host"] == HOST


async def test_discovery_txt_host_without_ipv4_record(
    hass: HomeAssistant, mock_client: MagicMock
) -> None:
    result = await _discover(hass, zeroconf_info(addresses=["2001:db8::46"], host=HOST))
    assert result["description_placeholders"]["host"] == HOST


@pytest.mark.parametrize("txt_host", ["", "Android.local", "2001:db8::46", "192.168.1"])
async def test_discovery_invalid_txt_host_falls_back(
    hass: HomeAssistant, mock_client: MagicMock, txt_host: str
) -> None:
    result = await _discover(hass, zeroconf_info(host=txt_host))
    assert result["description_placeholders"]["host"] == HOST


async def test_discovery_known_device_keeps_txt_host(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A wrong resolved address must not overwrite the address the device reports."""
    mock_config_entry.add_to_hass(hass)
    result = await _discover(hass, zeroconf_info(addresses=["192.168.1.35"], host=HOST))
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == HOST


async def test_discovery_already_configured_updates_host(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await _discover(hass, zeroconf_info(addresses=["192.168.1.77"]))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == "192.168.1.77"
    mock_client.get_device_info.assert_not_called()


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (EversoloConnectionError("x"), "cannot_connect"),
        (EversoloTimeoutError("x"), "cannot_connect"),
        (EversoloResponseError("x"), "invalid_response"),
    ],
)
async def test_discovery_confirm_errors(
    hass: HomeAssistant, mock_client: MagicMock, error: Exception, reason: str
) -> None:
    result = await _discover(hass, zeroconf_info())
    mock_client.get_device_info.side_effect = error
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


async def test_discovery_confirm_other_device(hass: HomeAssistant, mock_client: MagicMock) -> None:
    result = await _discover(hass, zeroconf_info())
    mock_client.get_device_info.return_value = device_info(net_mac="80:0a:80:00:00:02")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_user_step_while_discovery_in_progress(
    hass: HomeAssistant, mock_client: MagicMock
) -> None:
    discovery = await _discover(hass, zeroconf_info())
    assert discovery["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MAC
    # Home Assistant drops the now-redundant discovery flow.
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
