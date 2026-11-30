## Context

The integration (change `add-dmp-a6-ha-integration`) is set up by entering a host. A DMP-A6 on
the network announces itself via mDNS. Browsing a real device (firmware v1.6.40) shows:

- Service type `_eversolo._tcp`, port 9529, instance name = device UUID.
- Hostname `Android.local.` — generic, so it cannot be used to address the device.
- TXT record keys include `net_mac`, `deviceName`, `disName`, `name`, `host` (IPv4), `port`,
  `uuid`, `ableRemoteBoot=false`. There is no model field.

Home Assistant passes these as `ZeroconfServiceInfo` with `properties` decoded to strings; key
case is preserved (`net_mac`, `deviceName`).

## Goals / Non-Goals

**Goals:**
- Offer a switched-on streamer automatically, with one click to add it.
- Keep the stored address current for configured devices.
- One code path for creating entries, so manual and discovered entries are identical.

**Non-Goals:**
- See the proposal: model filtering, DHCP/SSDP, discovery while off, TXT-only setup.

## Decisions

### D1: Match on the service type only
`manifest.json` gets `"zeroconf": ["_eversolo._tcp.local."]`. The type is specific to Eversolo,
so no property matcher is needed. Property matchers would also have to handle the
mixed-case TXT keys, which adds risk for no gain.

### D2: Unique ID from TXT `net_mac`, before any network call
The zeroconf step sets the unique ID to `format_mac(net_mac)` and calls
`_abort_if_unique_id_configured(updates={host, port})`. Repeated announcements, ignored
devices and configured devices are handled without contacting the device. A missing `net_mac`
aborts with `no_mac`.
- *Alternative: unique ID from the instance UUID.* The manual flow already keys on the MAC, so
  the UUID would not match existing entries.

### D3: Address from the zeroconf IP, IPv4 only
The host is `discovery_info.ip_address` if it is IPv4, otherwise the first IPv4 address in
`ip_addresses`. If there is none, the flow aborts with `no_ipv4`. The `Android.local.` hostname
is not used. Port is `discovery_info.port`, falling back to 9529.
- *Why not the TXT `host` key?* Home Assistant's resolved address is the one it just received
  packets from; the TXT value is the device's own claim and is not needed.

### D4: Confirmation fetches device info and shares entry creation
`zeroconf_confirm` is a confirm-only form titled with the TXT `deviceName` (fallback `name`,
then `Eversolo`). On submit it calls `get_device_info()` and passes the result to the same
helper the user step uses. Connection or timeout errors abort with `cannot_connect`, and a
response error aborts with `invalid_response`. If the MAC from `getModel` differs from the TXT
MAC, the flow aborts with `unique_id_mismatch`.

### D5: Manual step does not block on discovery
The user step calls `async_set_unique_id(mac, raise_on_progress=False)`, as core integrations
do. Otherwise a user typing an address would be refused with `already_in_progress` because a
discovery card for the same device is open.

## Risks / Trade-offs

- [Other Eversolo models are offered] → Intended: they share the API and are expected to work.
  Matches the manual step's behavior. Users can ignore the discovery card.
- [Device announces only while on] → Address updates happen only while it is on. That is the
  only time the address matters for control anyway.
- [Address update reloads the entry] → Happens only when host or port actually changed.
