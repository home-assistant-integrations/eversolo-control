## ADDED Requirements

### Requirement: Configurable turn-on action
The options flow SHALL offer a `turn_on_action` field using Home Assistant's action selector. The user can enter any action sequence, e.g. `remote.send_command` on an IR blaster with the learned A6 power code, or a script call. The field SHALL be optional. An empty value SHALL clear a previously configured action.

#### Scenario: Configure IR action
- **WHEN** the user saves the options with an action `remote.send_command` targeting `remote.living_room_ir` with command `eversolo_power`
- **THEN** the action is stored in the entry options and the entry reloads

#### Scenario: Clear action
- **WHEN** the user saves the options with an empty `turn_on_action`
- **THEN** no turn-on action is stored

### Requirement: Turn on via configured action
When a turn-on action is configured, the media player SHALL advertise `TURN_ON`. `turn_on` SHALL run the configured action with Home Assistant's script helper, with the media player's context and the variable `entity_id` set to the media player entity ID, but only while the device is off. The integration SHALL NOT try Wake-on-LAN or any API call to turn on the device, because the first-generation A6 can only be switched on by infrared.

#### Scenario: Turn on runs IR action
- **WHEN** `media_player.turn_on` is called and an action is configured
- **THEN** the configured action runs once and no Wake-on-LAN packet is sent

#### Scenario: Turn on while already on
- **WHEN** `media_player.turn_on` is called while the device is on
- **THEN** the configured action does not run, because IR power codes often toggle and would switch the device off

#### Scenario: Action fails
- **WHEN** the configured action raises an error
- **THEN** `turn_on` raises `HomeAssistantError` naming the failing action

### Requirement: Turn on not offered without action
When no turn-on action is configured, the media player SHALL NOT advertise `TURN_ON`.

#### Scenario: No action configured
- **WHEN** the entry has no `turn_on_action`
- **THEN** the media player's supported features do not include `TURN_ON`

### Requirement: Boot transition polling
After `turn_on` has run its action, the coordinator SHALL poll every 5 seconds for up to 120 seconds, or until the device answers. The media player state SHALL stay `off` until the device answers; it SHALL NOT be set to `on` optimistically. When the device answers, normal polling (10 seconds) SHALL resume. When 120 seconds pass without an answer, polling SHALL return to the off interval (30 seconds).

#### Scenario: Device boots
- **WHEN** `turn_on` runs and the device answers `getState` 40 seconds later
- **THEN** the state changes from `off` to the reported playback state within 5 seconds of the first answer and polling returns to 10 seconds

#### Scenario: IR code missed
- **WHEN** `turn_on` runs and the device does not answer within 120 seconds
- **THEN** the state stays `off` and polling returns to 30 seconds

### Requirement: Turn off over the network
The media player SHALL advertise `TURN_OFF`. `turn_off` SHALL call `power_off()` (`setPowerOption?tag=poweroff`). After a successful call the coordinator SHALL mark the device off immediately and SHALL treat connection errors in the following polls as the expected shutdown.

#### Scenario: Turn off
- **WHEN** `media_player.turn_off` is called while the device is on
- **THEN** `setPowerOption?tag=poweroff` is requested and the state becomes `off` without waiting for the next poll

#### Scenario: Turn off while already off
- **WHEN** `media_player.turn_off` is called while the device is off
- **THEN** no request is sent and no error is raised

### Requirement: Power state detection
The device SHALL be considered on exactly when the latest poll got a valid answer, and off when the latest poll failed with a connection or timeout error, or after a successful `turn_off`.

#### Scenario: Device switched on by the physical remote
- **WHEN** the device was off and a poll succeeds because someone used the IR remote
- **THEN** the state changes to on without any action from Home Assistant
