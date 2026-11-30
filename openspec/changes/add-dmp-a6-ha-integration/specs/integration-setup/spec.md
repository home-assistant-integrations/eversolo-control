## ADDED Requirements

### Requirement: Integration manifest
The integration SHALL be a Home Assistant custom integration with domain `eversolo_control`, located at `custom_components/eversolo_control/`, with `config_flow: true`, `iot_class: local_polling`, `integration_type: device`, and a `requirements` entry pinning `eversolo-api` from its git repository to an exact commit. The repository SHALL contain a `hacs.json` so the integration can be installed as a HACS custom repository.

#### Scenario: Manifest is valid
- **WHEN** the manifest is loaded by Home Assistant's manifest validation in tests
- **THEN** it declares domain `eversolo_control`, `config_flow: true`, `iot_class: local_polling` and an `eversolo-api` git requirement pinned to a commit SHA

### Requirement: User config flow
The integration SHALL provide a user config step asking for `host` (required) and `port` (optional, default `9529`). On submit it SHALL call `get_device_info()` using Home Assistant's shared aiohttp session. On success it SHALL create an entry titled with the device name (falling back to the model), storing `host`, `port`, the normalized wired MAC, the model and the device name in the entry data.

#### Scenario: Successful setup
- **WHEN** the user enters a host and the device answers `getModel` with `net_mac` `80:0a:80:00:00:01` and `deviceName` `DMP-A6`
- **THEN** an entry titled `DMP-A6` is created with unique ID `80:0a:80:00:00:01` and the host, port, MAC and model stored in its data

#### Scenario: Device unreachable
- **WHEN** `get_device_info()` raises `EversoloConnectionError` or `EversoloTimeoutError`
- **THEN** the form is shown again with error `cannot_connect`, and the description tells the user that the device must be switched on during setup

#### Scenario: Unexpected response
- **WHEN** `get_device_info()` raises `EversoloResponseError`
- **THEN** the form is shown again with error `invalid_response`

#### Scenario: Device without MAC
- **WHEN** `get_device_info()` succeeds but `net_mac` is missing
- **THEN** the flow aborts with reason `no_mac`

### Requirement: Unique device identity
The config entry unique ID SHALL be the device's wired MAC, normalized with Home Assistant's `format_mac`. Adding a device that is already configured SHALL abort with `already_configured` and SHALL update the stored host and port of the existing entry if they changed.

#### Scenario: Same device, new IP
- **WHEN** the user adds a device whose MAC matches an existing entry but whose host differs
- **THEN** the flow aborts with `already_configured` and the existing entry's host is updated

### Requirement: Reconfigure flow
The integration SHALL provide a reconfigure step that lets the user change host and port of an existing entry. It SHALL validate the new address like the user step and SHALL abort with `unique_id_mismatch` if the device at the new address has a different MAC.

#### Scenario: Reconfigure to a different device
- **WHEN** the user reconfigures an entry to a host that answers with a different `net_mac`
- **THEN** the flow aborts with `unique_id_mismatch` and the entry is unchanged

### Requirement: Setup while device is off
Setting up a config entry SHALL succeed while the device is unreachable. It SHALL NOT raise `ConfigEntryNotReady` for connection or timeout errors, because a first-generation A6 is normally off. The device registry entry SHALL be created from the stored entry data (manufacturer `Eversolo`, model, name, MAC connection). The firmware version SHALL be added from `get_device_info()` the first time the device is reachable.

#### Scenario: Home Assistant starts while A6 is off
- **WHEN** the entry is set up and every request to the device fails with a connection error
- **THEN** setup succeeds, the device appears in the device registry with its stored model and MAC, and the media player state is `off`

#### Scenario: Firmware filled in later
- **WHEN** the device becomes reachable for the first time after setup and reports firmware `v1.6.40`
- **THEN** the device registry entry's `sw_version` is updated to `v1.6.40`

### Requirement: Polling coordinator
The integration SHALL use one `DataUpdateCoordinator` per entry that fetches `get_music_state()` and `get_audio_io()` together. The polling interval SHALL be 10 seconds while the device is on and 30 seconds while it is off. The coordinator data SHALL expose an `is_on` flag, the latest music state and audio I/O state (or `None` while off), and the last known lists of input and output names.

#### Scenario: Interval follows power state
- **WHEN** a poll fails with a connection error after the device was on
- **THEN** `is_on` becomes false and the next poll is scheduled 30 seconds later

#### Scenario: Last known sources kept
- **WHEN** the device goes off after the inputs `Network`, `USB-DAC`, `Optical` were reported
- **THEN** the coordinator still exposes those input names

### Requirement: Off versus unavailable
Connection and timeout errors from the device SHALL be treated as "device off" and SHALL NOT mark entities unavailable. `EversoloResponseError` (the device answered with an error or garbage) SHALL raise `UpdateFailed`, which makes entities unavailable until the next successful poll.

#### Scenario: Connection refused
- **WHEN** a poll raises `EversoloConnectionError`
- **THEN** the media player is available with state `off`

#### Scenario: Device answers with garbage
- **WHEN** a poll raises `EversoloResponseError`
- **THEN** the coordinator update fails and the entities are unavailable

### Requirement: Unload and reload
Unloading an entry SHALL unload all platforms. Changing the options SHALL reload the entry. The client SHALL use Home Assistant's shared aiohttp session, so unloading SHALL NOT close that session.

#### Scenario: Options change reloads
- **WHEN** the user saves new options
- **THEN** the config entry is reloaded and the new options take effect

### Requirement: Diagnostics
The integration SHALL provide config entry diagnostics containing the entry data and options, the latest coordinator data, and the raw device info, with the MAC addresses, IP address and host redacted.

#### Scenario: Diagnostics are redacted
- **WHEN** the user downloads diagnostics
- **THEN** the output contains no MAC address, IP address or host value of the device

### Requirement: Translations
All config flow, options flow, error, abort and entity name strings SHALL be defined in `strings.json` and `translations/en.json`. Entities SHALL use `has_entity_name = True` with translation keys.

#### Scenario: Entity names are translated
- **WHEN** the integration is loaded with the English translations
- **THEN** the output select entity is named `<device name> Audio output`
