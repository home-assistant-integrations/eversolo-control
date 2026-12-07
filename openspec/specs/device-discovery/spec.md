# device-discovery Specification

## Purpose
Zeroconf (mDNS) discovery of Eversolo DMP-Ax streamers: Home Assistant offers an announced device for setup, identifies it by its MAC address, and follows its address when it changes. Introduced by change `add-zeroconf-discovery`.

## Requirements

### Requirement: Zeroconf matcher
The integration manifest SHALL declare a zeroconf matcher for the service type
`_eversolo._tcp.local.` so that Home Assistant starts a discovery flow when an Eversolo streamer
announces itself.

#### Scenario: Manifest declares the matcher
- **WHEN** the manifest is loaded
- **THEN** its `zeroconf` list contains `_eversolo._tcp.local.`

### Requirement: Discovery flow
When a `_eversolo._tcp` service is discovered, the config flow SHALL set the unique ID to the
TXT `net_mac`, normalized with `format_mac`, and SHALL show a confirmation step titled with the
TXT `deviceName` (falling back to `name`, then `Eversolo`) and the discovered address. The host
SHALL be the TXT `host` when it is a valid IPv4 address, otherwise the first discovered IPv4
address; the port SHALL be the discovered port (default `9529`). The TXT `host` comes first
because the service's SRV target is the generic `Android.local`, whose resolved address can
belong to another Android device. On confirmation the flow SHALL call `get_device_info()` and
create the same entry as the user step.

#### Scenario: Device discovered and confirmed
- **WHEN** a service with `net_mac` `80:0a:80:00:00:01`, `deviceName` `DMP-A6`, address
  `192.168.1.46` and port `9529` is discovered and the user confirms
- **THEN** an entry titled `DMP-A6` is created with unique ID `80:0a:80:00:00:01`, host
  `192.168.1.46`, port `9529`, and the MAC, model and name from `get_device_info()`

#### Scenario: TXT record without MAC
- **WHEN** a discovered service has no `net_mac` property
- **THEN** the flow aborts with `no_mac` without contacting the device

#### Scenario: TXT host differs from the resolved address
- **WHEN** a discovered service resolves to `192.168.1.35` and its TXT `host` is `192.168.1.46`
- **THEN** the flow uses host `192.168.1.46`

#### Scenario: TXT host is not an IPv4 address
- **WHEN** a discovered service's TXT `host` is missing, empty, a hostname or an IPv6 address
- **THEN** the flow uses the first discovered IPv4 address

#### Scenario: Only IPv6 addresses
- **WHEN** a discovered service has no valid TXT `host` and no IPv4 address
- **THEN** the flow aborts with `no_ipv4`

#### Scenario: Device unreachable on confirm
- **WHEN** the user confirms and `get_device_info()` raises a connection or timeout error
- **THEN** the flow aborts with `cannot_connect`

#### Scenario: Different device answers on confirm
- **WHEN** the user confirms and `get_device_info()` reports a MAC different from the TXT `net_mac`
- **THEN** the flow aborts with `unique_id_mismatch` and no entry is created

### Requirement: Address update for configured devices
If a discovered device's MAC matches an existing config entry, the flow SHALL abort with
`already_configured` and SHALL update the entry's host and port when they differ, which reloads
the entry.

#### Scenario: Device got a new IP
- **WHEN** a configured device with host `192.168.1.46` is discovered at `192.168.1.77`
- **THEN** the flow aborts with `already_configured` and the entry's host is `192.168.1.77`

#### Scenario: New IP arrives while the entry is still being set up
- **WHEN** the entry's host changes from `192.168.1.46` to `192.168.1.77` while its setup is
  still waiting on `192.168.1.46` (Home Assistant does not reload an entry in that state)
- **THEN** setup schedules a reload when it finishes, and the reloaded entry polls
  `192.168.1.77`

### Requirement: Manual setup alongside discovery
The manual user step SHALL NOT abort because a discovery flow for the same device is in progress.

#### Scenario: User adds a device that has an open discovery card
- **WHEN** a discovery flow for `80:0a:80:00:00:01` is waiting for confirmation and the user adds
  the same device manually
- **THEN** the manual flow creates the entry
