"""Config flow for the Eversolo DMP-Ax integration."""

from __future__ import annotations

from ipaddress import IPv4Address
from typing import Any

import probatio
from eversolo_api import (
    DeviceInfo,
    EversoloClient,
    EversoloConnectionError,
    EversoloResponseError,
    EversoloTimeoutError,
)
from homeassistant.config_entries import (
    SOURCE_ZEROCONF,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import (
    CONF_DEVICE_NAME,
    CONF_MAC,
    CONF_MODEL,
    CONF_TURN_ON_ACTION,
    DEFAULT_PORT,
    DOMAIN,
)


def _address_schema(host: str | None = None, port: int = DEFAULT_PORT) -> probatio.Schema:
    host_key = (
        probatio.Required(CONF_HOST) if host is None else probatio.Required(CONF_HOST, default=host)
    )
    return probatio.Schema(
        {
            host_key: str,
            probatio.Optional(CONF_PORT, default=port): probatio.All(
                probatio.Coerce(int), probatio.Range(min=1, max=65535)
            ),
        }
    )


async def _async_get_device_info(hass: HomeAssistant, host: str, port: int) -> DeviceInfo:
    client = EversoloClient(host, port, session=async_get_clientsession(hass))
    return await client.get_device_info()


def _discovered_ipv4(discovery_info: ZeroconfServiceInfo) -> str | None:
    """Return the device's IPv4 address.

    Prefers the `host` the device writes into its TXT record: the service points
    at the generic hostname `Android.local`, which other Android devices on the
    network may answer for, so its resolved address can belong to another device.
    Falls back to the resolved addresses, the most recent first.
    """
    try:
        return str(IPv4Address(discovery_info.properties.get("host") or ""))
    except ValueError:
        pass
    for address in (discovery_info.ip_address, *discovery_info.ip_addresses):
        if isinstance(address, IPv4Address):
            return str(address)
    return None


class EversoloConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Eversolo."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_host = ""
        self._discovered_port = DEFAULT_PORT
        self._discovered_name = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> EversoloOptionsFlow:
        return EversoloOptionsFlow()

    async def _async_validate(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> DeviceInfo | None:
        try:
            return await _async_get_device_info(
                self.hass, user_input[CONF_HOST], user_input[CONF_PORT]
            )
        except EversoloConnectionError, EversoloTimeoutError:
            errors["base"] = "cannot_connect"
        except EversoloResponseError:
            errors["base"] = "invalid_response"
        return None

    async def _async_create_from_info(
        self, info: DeviceInfo, host: str, port: int
    ) -> ConfigFlowResult:
        """Create the entry from getModel data; shared by the user and zeroconf steps."""
        if not info.net_mac:
            return self.async_abort(reason="no_mac")
        mac = format_mac(info.net_mac)
        if self.source == SOURCE_ZEROCONF and mac != self.unique_id:
            # The address now answers for a different device than the one announced.
            return self.async_abort(reason="unique_id_mismatch")
        # Don't refuse a manual setup because a discovery card for the device is open.
        await self.async_set_unique_id(mac, raise_on_progress=False)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
        name = info.device_name or info.display_model or info.model or "Eversolo"
        return self.async_create_entry(
            title=name,
            data={
                CONF_HOST: host,
                CONF_PORT: port,
                CONF_MAC: mac,
                CONF_MODEL: info.display_model or info.model,
                CONF_DEVICE_NAME: name,
            },
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            info = await self._async_validate(user_input, errors)
            if info is not None:
                return await self._async_create_from_info(
                    info, user_input[CONF_HOST], user_input[CONF_PORT]
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(_address_schema(), user_input),
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """Handle a `_eversolo._tcp` announcement."""
        props = discovery_info.properties
        mac = props.get("net_mac")
        if not mac:
            return self.async_abort(reason="no_mac")
        host = _discovered_ipv4(discovery_info)
        if host is None:
            return self.async_abort(reason="no_ipv4")
        port = discovery_info.port or DEFAULT_PORT

        await self.async_set_unique_id(format_mac(mac))
        # Known device: keep its address current (reloads only if it changed).
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})

        self._discovered_host = host
        self._discovered_port = port
        self._discovered_name = props.get("deviceName") or props.get("name") or "Eversolo"
        self.context["title_placeholders"] = {"name": self._discovered_name}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the user to add the discovered device."""
        if user_input is not None:
            try:
                info = await _async_get_device_info(
                    self.hass, self._discovered_host, self._discovered_port
                )
            except EversoloConnectionError, EversoloTimeoutError:
                return self.async_abort(reason="cannot_connect")
            except EversoloResponseError:
                return self.async_abort(reason="invalid_response")
            return await self._async_create_from_info(
                info, self._discovered_host, self._discovered_port
            )

        self._set_confirm_only()
        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={
                "name": self._discovered_name,
                "host": self._discovered_host,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            info = await self._async_validate(user_input, errors)
            if info is not None:
                if not info.net_mac:
                    return self.async_abort(reason="no_mac")
                await self.async_set_unique_id(format_mac(info.net_mac))
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_HOST: user_input[CONF_HOST],
                        CONF_PORT: user_input[CONF_PORT],
                    },
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_address_schema(entry.data[CONF_HOST], entry.data[CONF_PORT]),
            errors=errors,
        )


class EversoloOptionsFlow(OptionsFlowWithReload):
    """Options: the action that switches the device on (IR)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            action = user_input.get(CONF_TURN_ON_ACTION)
            return self.async_create_entry(data={CONF_TURN_ON_ACTION: action} if action else {})

        current = self.config_entry.options.get(CONF_TURN_ON_ACTION)
        schema = probatio.Schema(
            {
                probatio.Optional(
                    CONF_TURN_ON_ACTION,
                    description={"suggested_value": current},
                ): selector.ActionSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
