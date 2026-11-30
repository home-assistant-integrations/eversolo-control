## Why

Setting up a DMP-Ax streamer means finding its IP address first. The device announces itself over
mDNS as `_eversolo._tcp` (verified on a DMP-A6, firmware v1.6.40), with its wired MAC in the TXT
record. Home Assistant can use that to offer the device on the integrations page, and to follow
it when its DHCP address changes. The first change left discovery for a later change; this is it.

## What Changes

- The manifest declares a zeroconf matcher for `_eversolo._tcp.local.`.
- A new `zeroconf` config flow step reads `net_mac` from the TXT record, uses it as the unique
  ID, and asks the user to confirm. On confirm it calls `get_device_info()` and creates the same
  entry as the manual step.
- If the discovered device is already configured, the flow aborts and updates the stored host
  and port. An address change is picked up the next time the device announces itself.
- The manual user step no longer aborts while a discovery flow for the same device is open;
  whichever finishes first creates the entry and the other one is dropped by Home Assistant.

## Capabilities

### New Capabilities
- `device-discovery`: zeroconf discovery of Eversolo streamers, confirmation step, and host
  updates for configured devices.

### Modified Capabilities
- None. `integration-setup` is still part of the unarchived change `add-dmp-a6-ha-integration`;
  the manual flow keeps its behavior.

## Impact

- `manifest.json` (`zeroconf` key), `config_flow.py`, `strings.json`, `translations/en.json`,
  `tests/test_config_flow.py`, README.
- No new dependencies. Home Assistant's `zeroconf` integration provides the discovery data.

## Non-goals

- Filtering by model. Like the manual step, discovery offers any device that announces
  `_eversolo._tcp`; other DMP-Ax models are expected to work.
- DHCP or SSDP discovery.
- Discovering a device that is switched off. A streamer does not announce itself while
  off, so it is offered the next time it is on.
- Using TXT values (name, model) without contacting the device. The TXT record has no model
  field, so confirmation reads `getModel` like the manual step.
