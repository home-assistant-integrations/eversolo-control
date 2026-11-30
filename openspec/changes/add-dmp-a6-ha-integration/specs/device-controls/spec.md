## ADDED Requirements

### Requirement: Audio output select
Each entry SHALL create a `select` entity (translation key `audio_output`) whose options are the names of the audio outputs (last known list while off) and whose current option is the name of the output at `output_index`. Selecting an option SHALL call `set_output()` with that output's tag and refresh the coordinator. The entity SHALL be unavailable while the device is off.

#### Scenario: Switch to XLR
- **WHEN** the user selects `XLR` and that output has tag `XLR`
- **THEN** `setOutInputList?tag=XLR` is requested and the select shows `XLR` after the refresh

#### Scenario: Device off
- **WHEN** the device is off
- **THEN** the select entity is unavailable

### Requirement: Audio input select
Each entry SHALL create a `select` entity (translation key `audio_input`) whose options are the names of the audio inputs (last known list while off) and whose current option is the name of the input at `input_index`. Selecting an option SHALL call `set_input()` with that input's tag and refresh the coordinator. An option that matches no known input SHALL be rejected with a service validation error without contacting the device. The entity SHALL be unavailable while the device is off. It offers the same choice as the media player's source list.

#### Scenario: Switch to the coaxial input
- **WHEN** the user selects `Koaxialer Eingang` and that input has tag `RCA`
- **THEN** `setInputList?tag=RCA` is requested and the select shows `Koaxialer Eingang` after the refresh

#### Scenario: Unknown input
- **WHEN** the user selects an option that is not a known input name
- **THEN** a service validation error is raised and no request is sent

#### Scenario: Device off
- **WHEN** the device is off
- **THEN** the select entity is unavailable

### Requirement: Reboot button
Each entry SHALL create a `button` entity with device class `restart` (translation key `reboot`, entity category `config`) that calls `reboot()`. It SHALL be unavailable while the device is off.

#### Scenario: Press reboot
- **WHEN** the reboot button is pressed while the device is on
- **THEN** `setPowerOption?tag=reboot` is requested

### Requirement: Screen button
Each entry SHALL create a `button` entity (translation key `screen`, entity category `config`) that calls `set_power_option(PowerAction.SCREEN)` to toggle the front display on or off (each press flips it). It SHALL be unavailable while the device is off.

#### Scenario: Press screen
- **WHEN** the screen button is pressed while the device is on
- **THEN** `setPowerOption?tag=screen` is requested

### Requirement: Diagnostic output sensors
Each entry SHALL create diagnostic sensors from the music state's playback output info: `output_decoder` (string, e.g. `PCM`), `output_sample_rate` (Hz, device class `frequency`, unit `Hz`) and `output_bit_depth` (bits). They SHALL be disabled by default, report `None` when the value is missing or `0`, and be unavailable while the device is off.

#### Scenario: PCM output
- **WHEN** the device reports decoder `PCM`, sample rate `48000` and bits `24`
- **THEN** the sensors report `PCM`, `48000 Hz` and `24`

#### Scenario: Zero bit depth
- **WHEN** the device reports bits `0`
- **THEN** the bit-depth sensor reports `None`

### Requirement: Button and select error handling
`EversoloError` raised when pressing a button or selecting an option SHALL be re-raised as `HomeAssistantError`.

#### Scenario: Reboot fails
- **WHEN** `reboot()` raises `EversoloConnectionError`
- **THEN** the button press fails with `HomeAssistantError`
