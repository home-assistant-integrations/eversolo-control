## ADDED Requirements

### Requirement: Media player entity
Each config entry SHALL create one `media_player` entity with device class `receiver`, linked to the device, with no own name (it takes the device name). Its unique ID SHALL be the entry unique ID.

#### Scenario: Entity created
- **WHEN** an entry for MAC `80:0a:80:00:00:01` named `DMP-A6` is set up
- **THEN** an entity `media_player.dmp_a6` with unique ID `80:0a:80:00:00:01` exists

### Requirement: Playback state mapping
While the device is on, the state SHALL be `playing` for `PlaybackState.PLAYING`, `paused` for `PlaybackState.PAUSED` and `idle` otherwise. While the device is off the state SHALL be `off`.

#### Scenario: Playing
- **WHEN** `getState` reports `state` `3`
- **THEN** the media player state is `playing`

#### Scenario: Unknown code
- **WHEN** `getState` reports a state code not in `PlaybackState`
- **THEN** the media player state is `idle`

### Requirement: Track metadata and position
While on, the entity SHALL expose `media_title`, `media_artist` and `media_album_name` from the current track, `media_content_type` `music`, `media_duration` and `media_position` in seconds from `duration_ms` and `position_ms`, and `media_position_updated_at` set to the coordinator update time. Missing values SHALL be `None`. All of these SHALL be `None` while off.

#### Scenario: Kraftwerk track
- **WHEN** `getState` reports title `The Model`, artist `Kraftwerk`, album `Minimum-Maximum`, position `61000`, duration `222000`
- **THEN** the entity exposes those strings, `media_position` `61` and `media_duration` `222`

### Requirement: Transport controls
The entity SHALL advertise `PLAY`, `PAUSE`, `PLAY_PAUSE` (via `media_play_pause`), `STOP`, `NEXT_TRACK`, `PREVIOUS_TRACK` and `SEEK`. `media_play` SHALL call `play_pause()` only when not playing. `media_pause` SHALL call `play_pause()` only when playing. `media_play_pause` SHALL call `play_pause()`. `media_stop` SHALL send `Key.MEDIA_STOP`. Next and previous SHALL call `next_track()` and `previous_track()`. `media_seek(position)` SHALL call `seek_music(int(position * 1000))`. After each command the coordinator SHALL refresh.

#### Scenario: Play while paused
- **WHEN** `media_play` is called while the state is `paused`
- **THEN** `playOrPause` is requested once

#### Scenario: Play while playing
- **WHEN** `media_play` is called while the state is `playing`
- **THEN** no request is sent

#### Scenario: Seek
- **WHEN** `media_seek` is called with `90.5`
- **THEN** `seekTo?time=90500` is requested

### Requirement: Volume
The entity SHALL advertise `VOLUME_STEP` and `VOLUME_MUTE`, and SHALL NOT advertise `VOLUME_SET` (the device has no absolute volume). `volume_up` and `volume_down` SHALL call the client's matching methods. `volume_level` SHALL be `(current - min) / (max - min)` from the reported volume info, or `None` if any value is missing or `max == min`. `is_volume_muted` SHALL reflect `VolumeInfo.is_muted`. `mute_volume(mute)` SHALL call `toggle_mute()` only when `mute` differs from the current mute state.

#### Scenario: Read-only level
- **WHEN** the device reports current `30`, min `0`, max `100`
- **THEN** `volume_level` is `0.3`

#### Scenario: Mute already muted
- **WHEN** `mute_volume(True)` is called while `is_volume_muted` is true
- **THEN** no request is sent

### Requirement: Repeat and shuffle
The entity SHALL advertise `REPEAT_SET` and `SHUFFLE_SET`, mapping the single device `LoopMode` as follows: `LIST_LOOP` → repeat `all`, shuffle off; `SINGLE_LOOP` → repeat `one`, shuffle off; `SEQUENTIAL` → repeat `off`, shuffle off; `SHUFFLE` → repeat `off`, shuffle on. `set_repeat(all|one|off)` SHALL set `LIST_LOOP`, `SINGLE_LOOP` or `SEQUENTIAL` (which turns shuffle off). `set_shuffle(True)` SHALL set `SHUFFLE`; `set_shuffle(False)` SHALL set `SEQUENTIAL`.

#### Scenario: Enable shuffle
- **WHEN** `set_shuffle(True)` is called
- **THEN** `setLoopMode?loop=2` is requested

#### Scenario: Repeat one
- **WHEN** `set_repeat("one")` is called
- **THEN** `setLoopMode?loop=1` is requested

### Requirement: Input source selection
The entity SHALL advertise `SELECT_SOURCE`. `source_list` SHALL be the names of the audio inputs, using the last known list while off. `source` SHALL be the name of the input at `input_index`, or `None` while off. `select_source(name)` SHALL call `set_input()` with the tag of the input with that name, and SHALL raise `ServiceValidationError` for an unknown name.

#### Scenario: Select optical input
- **WHEN** `select_source("Optical")` is called and the input `Optical` has tag `XY`
- **THEN** `setInputList?tag=XY` is requested

#### Scenario: Unknown source
- **WHEN** `select_source("Phono")` is called and no input has that name
- **THEN** `ServiceValidationError` is raised and no request is sent

### Requirement: Commands while off
While the device is off, every command except `turn_on` SHALL raise `HomeAssistantError` with a message that the device is off, without sending a request (`turn_off` is a no-op, see power-control).

#### Scenario: Next track while off
- **WHEN** `media_next_track` is called while the state is `off`
- **THEN** `HomeAssistantError` is raised and no request is sent

### Requirement: Command error handling
`EversoloError` raised by any client call from an entity action SHALL be re-raised as `HomeAssistantError` with a translated message.

#### Scenario: Timeout on play
- **WHEN** `play_pause()` raises `EversoloTimeoutError`
- **THEN** the service call fails with `HomeAssistantError`
